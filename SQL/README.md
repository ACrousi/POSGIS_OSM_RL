# PostGIS RL Tuning Benchmark: Taiwan OSM Dataset

這是一個專為 **強化學習 (Reinforcement Learning, RL)** 設計的 PostgreSQL/PostGIS 效能基準測試集。

本專案的目標是訓練一個 RL Agent，使其能自動調整資料庫參數（Configuration Tuning），以在 **OpenStreetMap (Taiwan)** 資料集上達到最佳效能。

## 🎯 核心設計理念 (Core Philosophy)

在資料庫調校中，沒有「一組永遠適用」的神奇參數。這 8 個 SQL 查詢經過精心設計，彼此之間存在 **資源競爭 (Resource Contention)** 與 **策略衝突 (Strategic Trade-off)**。

RL Model 必須學會權衡：
1.  **Throughput vs. Latency**: 大量並行查詢 vs. 單一複雜查詢。
2.  **JIT Overhead**: 為重型查詢開啟 JIT 編譯 vs. 避免輕型查詢的啟動延遲。
3.  **Memory Management**: 分配足夠記憶體給排序/雜湊 vs. 避免作業系統 OOM (Out of Memory)。

---

## ⚖️ 穩定性與確定性 (Stability & Determinism)

為了確保 RL Agent 能精確學習參數對效能的影響，我們對 SQL 查詢進行了嚴格的**確定性 (Deterministic)** 處理：
*   **移除隨機性 (No Randomness)**: 所有的隨機採樣 (e.g., `ORDER BY RANDOM()`) 皆已替換為 `ORDER BY osm_id` 或其他確定性排序。
*   **消除雜訊 (Noise Reduction)**: 確保在相同參數配置下，每次執行 SQL 的 I/O Pattern 與運算路徑完全一致。
*   **學習穩定性**: 這讓 Reward Function 的波動純粹反映參數調整的優劣，而非資料採樣的變異，大幅提升 RL 訓練的收斂速度。

---

## 📂 SQL 測試場景與 RL 學習目標

本測試集分為四大類別，涵蓋了 PostGIS 資料庫的關鍵效能維度。

### 1. 基準線與延遲敏感型 (Availability & Latency)
這類查詢模擬 Web GIS 的即時請求（如 API Call）。

#### 📄 `Short Search.sql` (大安區小範圍查詢)
*   **場景**: 一個極快的小範圍 Bounding Box 查詢。
*   **RL 學習目標**:
    *   **避免殺雞用牛刀**: 學會**不**對此查詢開啟 Parallel Query 或 JIT。
    *   **參數**: `jit_above_cost`, `min_parallel_table_scan_size`.
    *   **懲罰機制**: 如果此查詢時間從 10ms 變 50ms，應給予極大的負分 (Negative Reward)。

---

### 2. 索引邏輯與 I/O 策略 (Indexing & I/O)
考驗優化器 (Query Planner) 選擇正確路徑的能力。

#### 📄 `IndexScan&RandomPageCost.sql` (最近便利商店 kNN)
*   **場景**: 對大量建築物進行 kNN (K-Nearest Neighbors) 搜尋。極度依賴 GiST Index。
*   **RL 學習目標**:
    *   **正確評估 I/O 成本**: 如果 `random_page_cost` 設太高，Planner 會誤以為讀索引很貴，轉而使用全表掃描 (Seq Scan)，導致災難性延遲。
    *   **參數**: `random_page_cost`, `effective_cache_size`.

#### 📄 `MediumLoad.sql` (學校與公園交集)
*   **場景**: 中等資料量的 Join。這是個「陷阱題」。
*   **RL 學習目標**:
    *   **靈活應變**: 有時 Nested Loop (Index Join) 較快，有時 Hash Join 較快。RL 需找到平衡點，而不是盲目偏向某一種 Join 方式。

---

### 3. CPU 密集與平行運算 (CPU Bound & Parallelism)
需要多核心火力全開的重型運算。

#### 📄 `Space Intersaction1.sql` (森林道路長度計算)
*   **場景**: 複雜多邊形 (Forest) 與線段 (Road) 的幾何切割 (Intersection)。運算量極大。
*   **RL 學習目標**:
    *   **最大化利用 CPU**: 必須啟動 Parallel Workers 與 JIT 以加速幾何計算。
    *   **參數**: `max_parallel_workers_per_gather`, `jit`.

#### 📄 `OLAP.sql` (全台建築面積統計)
*   **場景**: 全表聚合運算 (Aggregation)。
*   **RL 學習目標**:
    *   **平行掃描**: 學習開啟 Parallel Seq Scan。

#### 📄 `Trigram & String Ops.sql` (模糊字串搜尋)
*   **場景**: 使用 `levenshtein()` 進行大量字串比對。
*   **RL 學習目標**:
    *   **JIT 表達式編譯**: 測試 JIT 是否能加速這類函式調用 (Expression Evaluation)。

---

### 4. 記憶體管理與大型物件 (Memory & Storage)
測試記憶體分配與大型資料處理能力。

#### 📄 `Memory Allocation.sql` (餐飲店 DBSCAN 分群)
*   **場景**: 視窗函數 (Window Function) 與分群演算法。
*   **RL 學習目標**:
    *   **防止 Spill-to-Disk**: 如果 `work_mem` 太小，資料會寫入暫存磁碟，導致效能驟降。
    *   **參數**: `work_mem`, `hash_mem_multiplier`.

#### 📄 `Simplification & TOAST.sql` (海岸線簡化)
*   **場景**: 讀取極巨大的多邊形 (Mega Polygons) 並進行簡化。
*   **RL 學習目標**:
    *   **TOAST 效能**: 測試大物件的解壓縮效率與 `shared_buffers` 的快取能力。

---

## ⚙️ RL 環境設置指南 (Setup Guide)

### 必要擴充套件 (Extensions)
執行測試前，請確保資料庫已安裝以下擴充套件：
```sql
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS fuzzystrmatch; -- 用於 Trigram & String Ops
```

### Reward Function 建議 (Reward Engineering)
為了訓練出穩健的模型，建議使用混合型的 Reward Function：

```python
def calculate_reward(benchmark_results):
    total_reward = 0
    
    # 1. 權重加總 (偏重長查詢的優化)
    total_reward -= (
        1.0 * time_olap + 
        2.0 * time_intersection + 
        1.5 * time_clustering
    )
    
    # 2. 懲罰項 (Penalty) - 關鍵！
    # 如果短查詢變慢超過 20%，給予重罰
    if time_short_search > (baseline_short * 1.2):
        total_reward -= 1000 
        
    # 如果 DBSCAN 因為 OOM 失敗
    if error_memory_allocation:
        total_reward -= 5000
        
    return total_reward
```

### 關鍵調優參數空間 (Action Space)
RL Agent 建議控制以下 PostgreSQL 參數 (括號內為建議範圍)：

1.  **Memory**:
    *   `shared_buffers` (1GB - 16GB)
    *   `work_mem` (4MB - 256MB)
2.  **Cost Parameters**:
    *   `random_page_cost` (1.0 - 4.0)
    *   `cpu_tuple_cost` (0.01 - 0.5)
3.  **Parallelism & JIT**:
    *   `max_parallel_workers_per_gather` (0 - 8)
    *   `min_parallel_table_scan_size` (8MB - 1GB)
    *   `jit` (on/off)
    *   `jit_above_cost` (10000 - 500000)

---

## 📊 目錄結構

```
.
├── IndexScan&RandomPageCost.sql (8.755s)
├── IndexScan&RandomPageCost_Light.sql (0.490s)
├── IndexScan&RandomPageCost_Heavy.sql (126.124s)
├── MediumLoad.sql (2.086s)
├── MediumLoad_Light.sql (2.086s)
├── Memory Allocation.sql (1.009s)
├── Memory Allocation_Heavy.sql (2.379s)
├── OLAP.sql (0.187s)
├── OLAP_Heavy.sql (1.239s)
├── Short Search.sql (0.173s)
├── Short Search_Heavy.sql (0.663s)
├── Simplification & TOAST.sql (0.173s)
├── Simplification & TOAST_Heavy.sql (0.333s)
├── Space Intersaction1.sql (11.083s)
├── Space Intersaction1_Heavy.sql (15.133s)
├── Space Intersaction1_Light.sql (2.083s)
├── Trigram & String Ops.sql (0.893s)
├── Trigram & String Ops_Heavy.sql (1.078s)
└── README.md
```