-- [SQL 2] 重分析：全台建築物總面積
-- 這條 SQL 需要 Parallel Seq Scan 才能快。如果 RL 為了遷就 SQL 1 而關掉平行運算，這條會變超慢。
-- 這條 SQL 渴望高 work_mem 和多核心。
-- 它與 SQL 1 是完全對立的：RL 必須找到一個參數組合，既能讓這條跑多核心，又不讓 SQL 1 觸發多核心（通常透過 min_parallel... 系列參數控制）。
SELECT 
    Count(*) AS total_buildings,
    Sum(ST_Area(way)) / 10000 AS total_area_hectares
FROM planet_osm_polygon
WHERE building IS NOT NULL;