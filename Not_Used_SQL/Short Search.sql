-- [SQL 1] 短查詢：小範圍路網
-- 如果 RL 把 JIT 強制開啟 (jit_above_cost 設太低)，這條原本 10ms 的 SQL 可能會變成 200ms (變慢 20 倍)
-- RL 必須學會提高 min_parallel_table_scan_size，避免對這種小查詢啟動平行運算。
-- RL 必須學會設定適當的 jit_above_cost，避免為此支付編譯成本。

WITH center AS (
    -- 隨機選一條主要道路作為中心
    SELECT way FROM planet_osm_line WHERE highway IN ('primary', 'trunk') ORDER BY osm_id DESC LIMIT 1
)
SELECT name, highway, ST_AsText(l.way)
FROM planet_osm_line l, center c
WHERE 
    -- 使用一個非常小的 Bounding Box (中心點外擴 200m)
    l.way && ST_Expand(c.way, 200)
    AND l.highway IS NOT NULL;