-- 測試領域： TOAST Decompression, CPU, I/O Throughput 
-- 情境： 台灣的海岸線或行政區界線（如南投縣）是非常巨大的多邊形（Mega Polygons），存放在 PostgreSQL 的 TOAST 表中。讀取它們需要「解壓縮 -> 處理 -> 壓縮」。 
-- 為什麼適合 RL： 如果您的 RL Agent 調高了 work_mem 但忽略了 I/O 相關參數，這類查詢會變慢。這測試的是系統處理「少數幾筆但極大資料」的能力。
-- huge_pages (作業系統層級)、shared_buffers（是否能快取大物件）、max_worker_processes。
SELECT 
    osm_id, 
    name, 
    ST_NPoints(way) AS original_points,
    -- 修正：這裡假設您的 way 是 Web Mercator (3857)，單位是公尺
    -- 如果是經緯度 (4326)，請記得改回 0.01 或 0.001
    ST_NPoints(ST_SimplifyPreserveTopology(way, 100)) AS simplified_points, 
    ST_Area(way) AS area
FROM planet_osm_polygon
WHERE admin_level IN ('2', '4', '6') 
   OR "natural" = 'coastline'  -- 加上雙引號
ORDER BY ST_NPoints(way) DESC, osm_id ASC 
LIMIT 50;