# 1141 Spatial Final Project: PostGIS RL Tuning

本專案旨在利用 **強化學習 (Reinforcement Learning)** 自動化調整 PostgreSQL/PostGIS 資料庫參數，以優化針對 OpenStreetMap (Taiwan) 資料集的空間查詢效能。

## 📂 專案結構 (Project Structure)

*   **`osm_docker/`**: Docker 環境設定，包含 PostGIS 資料庫與 OSM 資料匯入工具。
*   **`rl_tuning/`**: Python 強化學習核心程式碼 (Environment, Agent, Training Loop)。
*   **`SQL/`**: 用於訓練與評估的基準 SQL 查詢集合 (詳見 [SQL/README.md](SQL/README.md))。
*   **`final_report.md`**: 最終專案報告。

## ⚙️ 環境設定 (Configuration)

在開始之前，請務必設定必要的環境變數以確保專案安全性。

**1. 設定 OSM Docker 環境變數**

進入 `osm_docker` 目錄，複製範例設定檔並填入您的資料庫帳號密碼：

```bash
cd osm_docker
cp .env.example .env
```

編輯 `.env` 檔案，修改 `POSTGRES_USER` 和 `POSTGRES_PASSWORD`：

```ini
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password
POSTGRES_DB=taiwan_osm
```

**2. 設定 RL Tuning 環境變數**

進入 `rl_tuning` 目錄，同樣複製範例設定檔：

```bash
cd ../rl_tuning
cp .env.example .env
```

編輯 `.env` 檔案，確保資料庫連線資訊與 `osm_docker/.env` 中的設定一致：

```ini
DB_USER=your_username
DB_PASSWORD=your_password
```

---

## 🚀 快速開始 (Quick Start)

### 1. 啟動資料庫環境 (Database Setup)

本專案使用 Docker Compose 管理 PostGIS 資料庫。請確保您已安裝 Docker Desktop。

1.  將您的 OSM PBF 資料檔 (例如 `taiwan-latest.osm.pbf`) 放入 `osm_docker/` 目錄。
2.  進入 `osm_docker` 目錄並啟動容器：
    ```bash
    cd osm_docker
    docker-compose up -d
    ```
3.  等待資料匯入完成 (`osm_importer` 容器執行完畢)。

> **Tip**: 如果您需要匯入其他國家的 PBF 資料 (例如日本)，該如何做？
>
> 本專案提供了一個 PowerShell 腳本 `osm_docker/import_osm.ps1` 來自動化此流程 (包含建立新資料庫、安裝 PostGIS、匯入資料)。
>
> **使用方式**:
> ```powershell
> cd osm_docker
> ./import_osm.ps1 -Name "japan" -File "japan-latest.osm.pbf"
> ```
> *   這將會建立一個名為 `japan_osm` 的資料庫並匯入資料。
> *   請確認 PBF 檔案已存在於 `osm_docker` 目錄中。

### 2. 設定 Python 環境 (Python Setup)

建議使用 Conda 建立獨立的 Python 環境 (Python 3.10+)。

```bash
# 1. 優先安裝 PyTorch (搭配 CUDA 支援)
conda install pytorch torchvision torchaudio -c pytorch -c nvidia

# 2. 安裝其餘相依套件
pip install -r rl_tuning/requirements.txt
```

### 3. 執行強化學習訓練 (Training)

訓練 RL Agent 以學習最佳參數配置：

```bash
# 預設訓練模式 (訓練 100 steps)
python rl_tuning/main.py --mode train

# 指定步數
python rl_tuning/main.py --mode train --steps 1000
```
訓練過程的 Log 會儲存在 `rl_tuning/logs/`，模型會儲存在 `rl_tuning/models/`。

### 4. 評估與調校 (Evaluation & Tuning)

使用訓練好的模型對資料庫進行參數調校與效能評估：

```bash
# 使用預設模型 (models/sac_postgis_final.zip) 進行評估
python rl_tuning/main.py --mode tune

# 指定特定模型
python rl_tuning/main.py --mode tune --model rl_tuning/models/your_model.zip
```

## 📈 訓練結果範例 (Training Results)

下圖展示了 SAC Agent 在訓練過程中的收斂情況 (Reward vs. Time Steps)：

![Training Log](assets/tuning_log.png)

## 🛠️ 系統需求 (Requirements)

*   **OS**: Windows (WSL2 recommended)
*   **Docker**: Docker Desktop (with Docker Compose)
*   **Python**: 3.10+
*   **RAM**: 建議至少 16GB (因為涉及大量空間運算與 OSM 資料載入)

## 📝 更多細節

關於評估用的 SQL 查詢細節與設計理念，請參考 `SQL` 目錄下的說明文件。
