# 基於強化學習的 PostGIS 效能自動調校：期末專案報告
組員：113598061 古雲鄉、111599003郭振洋

## 摘要 (Abstract)
本專案旨在解決空間資料庫 (Spatial Database) 在混合負載下效能調校的困難問題。我們提出了一種基於 **深度強化學習 (Deep Reinforcement Learning, SAC)** 的自動化調校框架，針對 **PostgreSQL/PostGIS** 的關鍵參數進行動態優化。本研究的核心假設是：**「針對空間運算特性的動態參數調整，能比靜態啟發式規則帶來超過 15% 的效能提升。」** 我們選用 **台灣、瑞士、新加坡** 三地圖資進行驗證。實驗結果證實，RL 模型在三個資料集上分別取得了 **19.3%**, **20.2%**, **23.6%** 的顯著效能提升，成功驗證了研究假設，並展現了模型在不同地理特徵下的強健泛化能力。

---

## 1. 緒論 (Introduction)
隨著地理資訊系統 (GIS) 的普及，空間資料庫的效能調校變得日益複雜。傳統的規則式調校 (Rule-based Tuning) 往往難以應對多變的空間查詢負載 (Spatial Workloads)。本專案的目標是開發一個能夠「自我學習」的資料庫代理人 (Agent)，它能根據實際的查詢負載，動態調整記憶體、並行處理與成本估算等關鍵參數。

### 貢獻
1.  **自動化 RL 調校流程**: 建立了一套連接 Stable-Baselines3 (RL Agent) 與 Dockerized PostGIS 的完整訓練環境。
2.  **空間查詢基準測試**: 設計了 8 組涵蓋真實 GIS 情境的 SQL 測試，包含輕量級查詢與重型分析查詢。
3.  **顯著效能提升**: 實證顯示 RL 方法能有效解決空間索引與並行運算之間的資源衝突，達成約 **20% - 25%** 的整體加速，且具備跨資料集的泛化能力。

---

## 2. 文獻探討 (Literature Review and Related Works)
資料庫調校領域主要存在以下幾種方法：

*   **啟發式規則 (Heuristic rules, e.g., PGTune)**: 
    *   **評論**: 這是目前最常見的做法，根據硬體規格 (如 RAM 大小) 生成靜態配置。
    *   **比較**: PGTune 雖然比預設值好，但它「無視負載內容」。我們的 RL 方法則能針對「做了什麼查詢」進行特化調整。
*   **機器學習調校 (ML-based, e.g., OtterTune)**:
    *   **評論**: 學術界已有如 OtterTune (Supervised Learning) 或 CDBTune (RL) 等研究。
    *   **比較**: 大多數現有研究集中在一般關聯式資料庫 (OLTP/OLAP)。本專案的獨特性在於專注於 **PostGIS 擴充套件** 的特殊性，例如幾何運算對 `jit` 與 `max_parallel_workers` 的高度敏感性，這是通用調校工具常忽略的一環。

---

## 3. 問題描述 (Problem Statement)
### 場景 (Scenario)
假設一個地圖服務後端同時面臨兩類極端的請求：
1.  **高頻低延遲**: 「查詢使用者附近的便利商店」 (依賴 Index Scan，延遲需 < 100ms)。
2.  **低頻高運算**: 「計算某個森林區域內所有道路的總長度」 (依賴 CPU 平行運算與 JIT，耗時數秒)。

### 問題定義 (The Problem)
這兩類查詢對參數的需求是衝突的：
*   **衝突點**: 開啟 JIT (Just-In-Time) 編譯雖然能加速重型幾何計算，但其啟動成本 (Overhead) 會顯著拖慢短查詢。
*   **目標**: 我們將問題形式化為一個最佳化問題，目標是尋找一組參數配置 $\theta$，使得獎勵函數 $R$ (負的總查詢時間) 最大化：
    $$ \text{Maximize } E[\sum_{t} R(s_t, a_t)] $$

---

## 4. 提出的方法模型 (Proposed Models / Approaches)
我們採用 **深度強化學習 (Deep Reinforcement Learning)** 架構，具體使用 **SAC (Soft Actor-Critic)** 演算法，其能夠處理連續動作空間 (Continuous Action Space) 並具備良好的探索能力 (Entropy Regularization)。

### 1. 智慧代理人 (The Agent)
Agent 負責觀察資料庫狀態並輸出動作 (Action)。
*   **動作空間 (Action Space)**: 包含 7 個關鍵的 PostgreSQL 參數，標準化為 [0, 1] 區間：
    1.  `shared_buffers`: 資料庫快取大小，直接影響 I/O。
    2.  `work_mem`: 每個查詢操作可用的記憶體，影響排序與雜湊表效能 (避免 Disk Spill)。
    3.  `random_page_cost`: 影響 Query Planner 選擇索引掃描 (Index Scan) 的意願。
    4.  `cpu_tuple_cost`: 處理每一筆資料列 (Tuple) 的 CPU 成本估算。
    5.  `effective_cache_size`: 告知 Planner 系統有多少檔案快取可用。
    6.  `max_parallel_workers_per_gather`: 每個查詢可用於平行運算的執行緒數量。
    7.  `jit_above_cost`: 觸發 JIT 編譯的 Query Cost 門檻。

### 2. 環境互動 (Environment)
我們建立了一個 `PostGISEnv` 環境：
*   **執行步驟**: Agent 輸出參數 -> 修改 `postgresql.conf` -> 重啟 DB -> 執行 Benchmark -> 回傳 Reward。
#### 獎勵函數設計 (Reward Function Design)
我們採用 **平均改善率 (Average Percentage Improvement)** 作為核心獎勵信號，而非單純的總執行時間。

*   **公式**:
    $$ R = 10 \times \frac{1}{N} \sum_{i=1}^{N} \frac{T_{baseline}^{(i)} - T_{current}^{(i)}}{T_{baseline}^{(i)}} $$
    其中 $N$ 為查詢總數 ($N=8$)，$T_{baseline}^{(i)}$ 為第 $i$ 個查詢在預設配置下的耗時，$T_{current}^{(i)}$ 為當前配置的耗時。

*   **設計理由**:
    1.  **標準化 (Normalization)**: 實驗中的 SQL 查詢耗時差異巨大 (例如 `Short Search` 僅 0.1s，而 `Space Intersection` 需 10s)。若直接使用「總執行時間」作為獎勵，Agent 會傾向只優化長查詢 (因為其絕對數值影響最大)，而忽略短查詢。使用改善率 (%) 可以讓所有查詢對總獎勵有均等的貢獻權重。
    2.  **明確的方向性**:
        *   若效能提升 ($T_{current} < T_{baseline}$)，獎勵為正。
        *   若效能退步 ($T_{current} > T_{baseline}$)，獎勵為負 (Penalty)。
    3.  **信號放大**: 將結果乘以 10，是為了放大數值範圍，讓 SAC 的 Critic 網路更容易學習到梯度的變化方向，加速收斂。
---

## 5. 實驗結果 (Experiments)
### 實驗設計與 SQL 基準測試理念
本實驗的測試集設計參考自 `SQL/README.md`，核心理念在於模擬真實世界中**資源競爭 (Resource Contention)** 與 **策略衝突 (Strategic Trade-off)** 的場景。RL Agent 必須在不同類型的查詢需求間取得平衡，無法單純偏向某一類優化。

> **⚠️ 穩定性優化 (Stability Optimization)**: 
> 為了消除資料採樣雜訊對 RL 獎勵訊號的干擾，本實驗**全面移除了查詢中的隨機性**。所有的測試 SQL (如隨機選取中心點) 皆已修改 為確定性排序 (`ORDER BY osm_id`)。這確保了效能的任何變化都**完全歸因於參數調整**，而非資料分佈的隨機波動。

我們將 8 個 SQL 測試場景分為四大類，分別考驗資料庫不同維度的效能：

1.  **基準線與延遲敏感型 (Availability & Latency)**: `Short Search.sql`
2.  **索引邏輯與 I/O 策略 (Indexing & I/O)**: `IndexScan&RandomPageCost.sql`, `MediumLoad.sql`
3.  **CPU 密集與平行運算 (CPU Bound & Parallelism)**: `Space Intersaction1.sql`, `OLAP.sql`
4.  **記憶體管理與大型物件 (Memory & Storage)**: `Memory Allocation.sql`, `Simplification & TOAST`

### 實驗設置
*   **資料來源**: 台灣 (Taiwan)、瑞士 (Switzerland)、新加坡 (Singapore) OpenStreetMap 圖資。
*   **測試工具**: Python + PyTorch + Stable-Baselines3 (SAC Algorithm)。
*   **評估指標**: 查詢執行時間 (Wall-clock time)。
*   **比較基準**: PostgreSQL 預設配置 (Baseline)。

### 實驗結果數據
我們針對三個不同規模與特性的資料集進行了評估，RL 模型均展現了穩定的效能提升。

#### 1. 台灣 (Taiwan)
*   **整體效能提升**: **+19.30%** (10.87s -> 8.77s)

| Query Name                     | Baseline (s)    | Tuned (s)       | Improvement |
| :--- | :--- | :--- | :--- |
| IndexScan&RandomPageCost_Light | 0.1219          | 0.1166          | +4.38%      |
| MediumLoad                     | 1.2709          | 1.2718          | -0.07%      |
| Memory Allocation              | 6.5673          | 5.1215          | **+22.01%** |
| OLAP_Heavy                     | 1.7287          | 1.2297          | **+28.86%** |
| Short Search_Heavy             | 0.1827          | 0.1414          | **+22.59%** |
| Simplification & TOAST_Heavy   | 0.2697          | 0.1879          | **+30.34%** |
| Space Intersaction1_Light      | 0.2076          | 0.1969          | +5.17%      |
| Trigram & String Ops           | 0.5216          | 0.5071          | +2.78%      |

#### 2. 瑞士 (Switzerland)
*   **整體效能提升**: **+20.20%** (10.25s -> 8.18s)
*   **特性**: 擁有大量複雜地形 (阿爾卑斯山脈)，幾何運算負擔最重，但受惠於 Tuned 參數提升也最顯著。

| Query Name                     | Baseline (s)    | Tuned (s)       | Improvement |
| :--- | :--- | :--- | :--- |
| IndexScan&RandomPageCost_Light | 0.1132          | 0.1026          | +9.34%      |
| MediumLoad                     | 0.2418          | 0.2258          | +6.61%      |
| Memory Allocation              | 0.7108          | 0.6445          | +9.33%      |
| OLAP_Heavy                     | 7.5043          | 5.7308          | **+23.63%** |
| Short Search_Heavy             | 0.2816          | 0.2781          | +1.24%      |
| Simplification & TOAST_Heavy   | 0.7007          | 0.4744          | **+32.30%** |
| Space Intersaction1_Light      | 0.5746          | 0.5943          | -3.42%      |
| Trigram & String Ops           | 0.1216          | 0.1279          | -5.17%      |

#### 3. 新加坡 (Singapore)
*   **整體效能提升**: **+23.62%** (5.43s -> 4.15s)
*   **特性**: 高密度都會區，查詢速度極快。

| Query Name                     | Baseline (s)    | Tuned (s)       | Improvement |
| :--- | :--- | :--- | :--- |
| IndexScan&RandomPageCost_Light | 0.1066          | 0.1044          | +2.02%      |
| MediumLoad                     | 0.2069          | 0.2044          | +1.22%      |
| Memory Allocation              | 0.2662          | 0.2614          | +1.79%      |
| OLAP_Heavy                     | 4.0730          | 2.9107          | **+28.54%** |
| Short Search_Heavy             | 0.2303          | 0.2326          | -1.01%      |
| Simplification & TOAST_Heavy   | 0.4022          | 0.2739          | **+31.88%** |
| Space Intersaction1_Light      | 0.0997          | 0.1063          | -6.66%      |
| Trigram & String Ops           | 0.0441          | 0.0531          | -20.22%     |

### 參數調校分析 (Parameter Tuning Analysis)
RL 模型最終收斂出的參數配置展現了極具策略性的思考：

| Parameter | Baseline (Default) | RL Tuned | Analysis |
| :--- | :--- | :--- | :--- |
| **work_mem** | 4 MB | **21 MB** | 這是一個相對保守但精準的提升。21MB 足以應付大多數的排序操作，同時避免因為並行 worker 過多 (7個) 而導致總記憶體溢出 (OOM)。 |
| **random_page_cost** | 4.0 | **3.81** | 維持與預設值接近的高值。這是一個反直覺的結果，通常 SSD 會設為 1.1。但請結合下方的 `cpu_tuple_cost` 一起看。 |
| **cpu_tuple_cost** | 0.01 | **0.70** | **關鍵策略發現**。Agent 採取了「**高 CPU 懲罰**」策略。它將 Tuple 處理成本設為極高 (0.7)，這會強力懲罰所有需要掃描大量資料列的行為 (如 Seq Scan)。因此，即使 `random_page_cost` 很高，Planner 為了避免支付巨額的 Tuple Cost，依然會被迫選擇索引掃描 (Index Scan)。這證明 Agent 找到了一條非典型的優化路徑。 |
| **effective_cache_size** | 4 GB | **15.1 GB** | Agent 充分利用了系統記憶體資訊，告訴 Planner 有大量快取可用 (15GB)，進一步鼓勵 Index Only Scan。 |
| **max_parallel_workers_per_gather** | 2 | **7** | **效能提升主因**。Agent 發現 7 個 worker 能最大化 `OLAP` 與 `Simplification` 的效能 (+30%)，且由於 `work_mem` 控制得當 (21MB)，沒有造成系統崩潰。 |
| **shared_buffers** | 128 MB | **1.32 GB** | 新增的參數，成功被 Agent 利用來增加緩衝區命中率，減少 I/O 等待。 |
| **jit_above_cost** | 100000 | **374305** | 提高 JIT 門檻。Agent 學會只對「真正昂貴」的複雜查詢開啟 JIT，避免中小型查詢 (`Short Search`) 被 JIT 編譯時間拖累。 |

### 結果與模型行為深度探討 (Detailed Discussion)
1.  **策略性參數配置 (The "High Tuple Cost" Strategy)**:
    如果是人類 DBA，通常會直接降低 `random_page_cost` 來優化 SSD 上的索引使用。但 RL Agent 發現了另一種達成目的的方法：極大幅度提高 `cpu_tuple_cost` (0.01 -> 0.70)。
    *   **機制**: `cpu_tuple_cost` 是處理每一行資料的估計成本。全表掃描 (Seq Scan) 需要處理每一行，因此成本會隨著 table size 線性暴增。
    *   **效果**: 這迫使 Planner 即使在 `random_page_cost` 較高的情況下，也依然傾向選擇 Index Scan (因為 Index Scan 處理的 Tuple 數量遠少於全表)。這個策略成功在台灣/瑞士資料集上保持了 `IndexScan` 類查詢的高效能。

2.  **並行運算的紅利 (Parallelism Gains)**:
    在所有三個資料集中，`OLAP_Heavy` (聚合分析) 與 `Simplification & TOAST` (幾何簡化) 都展現了最穩定的效能提升 (+28% ~ +32%)。這直接歸功於 `max_parallel_workers_per_gather=7` 的決策。這證明了對於計算密集型的 GIS 操作，榨乾 CPU 多核心算力是提升效能的最有效手段。

3.  **泛化能力的展現 (Robust Generalization)**:
    模型僅在台灣資料上訓練，卻能在瑞士 (地形複雜) 與新加坡 (都會密集) 取得甚至優於台灣的改善幅度 (+20.2%, +23.6%)。
    *   **瑞士**: 由於地形複雜，幾何物件較大，更受益於 `max_parallel_workers=7` 與 `jit_above_cost` 的優化。
    *   **新加坡**: 雖然查詢極快，但 Tuned 參數依然能在 OLAP 查詢中擠出 28% 的效能，證明該策略具有通用性。

4.  **短查詢的權衡 (Trade-off on Short Queries)**:
    在新加坡資料集中，`Trigram` 與 `Space Intersection` 出現輕微退步 (-6% ~ -20%)。這可能是因為高 `cpu_tuple_cost` 的副作用：對於某些無法有效利用索引、必須掃描部分資料的運算，Planner 可能會高估其成本而選擇了次佳的執行計畫。然而，從總執行時間來看 (Total Time)，犧牲這些微小的短查詢效能 (< 0.01s 的差異)，換取重型查詢的大幅加速 (數秒的差異)，整體而言是極為划算的交換。

---

## 6. 結論 (Conclusion)
本專案成功驗證了使用強化學習優化 PostGIS 空間資料庫的可行性。我們不僅達成專案預設目標，更在台灣圖資的真實查詢場景中取得 **19.3% 的效能紅利**，在瑞士與新加坡資料集更分別達到 **20.2%** 與 **23.6%** 的提升。未來的研究方向可包含將此機制擴展至「線上即時調校 (Online Tuning)」，讓資料庫能隨著每日負載變化自動適應。

---

## 7. 其他 (Others)
### 團隊分工
*   **113598061 古雲鄉**: RL Agent 演算法實作、OSM 資料匯入與處理、SQL Benchmark 設計、實驗數據收集與結果分析。(50%)
*   **111599003 郭振洋**: PostGIS Docker 環境建置、OSM 資料匯入與處理、SQL Benchmark 設計、實驗數據收集與結果分析(50%)

### 專案時程表
*   **Week 2-4**: 題目發想與文獻回顧 
*   **Week 4-6**: 環境架設 (Docker + PostGIS) (已完成)
*   **Week 6-9**: 基準測試設計 (SQL Benchmarks) (已完成)
*   **Week 9-13**: RL 模型開發與訓練 (已完成)
*   **Week 13-17**: 最終實驗評估與報告撰寫 (已完成)

### 相關連結
[![View on GitHub](https://img.shields.io/badge/View_on_GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ACrousi/POSGIS_OSM_RL)

---
