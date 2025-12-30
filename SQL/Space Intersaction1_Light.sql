-- 設定優化參數 (針對大量幾何運算)
SET max_parallel_workers_per_gather = 4; -- 視您的 CPU 核心數調整
SET jit = off; -- 對於這種複雜幾何計算，有時 JIT 開銷大於收益，可嘗試關閉比較
SET work_mem = '64MB';

WITH center AS (
    -- 優化 1：不再隨機，而是選出「面積最大」的國家公園或森林
    -- 使用 ST_Area 排序，確保選到的是主要自然區域
    SELECT ST_Centroid(way) as center_point 
    FROM planet_osm_polygon 
    WHERE boundary = 'national_park' OR landuse = 'forest' 
    ORDER BY ST_Area(way) DESC 
    LIMIT 1
),
search_area AS (
    -- 優化 2：建立一個固定的搜尋框 (20km x 20km)
    -- ST_Expand(point, 10000) 代表半徑 10000 公尺
    SELECT ST_Expand(center_point, 10000) as bbox 
    FROM center
)
SELECT 
    l.highway,
    -- 計算精確長度
    SUM(ST_Length(ST_Intersection(l.way, p.way))) / 1000.0 AS km_in_nature
FROM 
    planet_osm_line l
JOIN 
    search_area sa ON l.way && sa.bbox -- 利用空間索引快速篩選範圍內的線
JOIN 
    planet_osm_polygon p 
    ON l.way && p.way AND ST_Intersects(l.way, p.way) -- 實際的幾何交集運算
WHERE 
    l.highway IN ('primary', 'secondary', 'tertiary', 'path', 'track')
    AND (
        p.landuse IN ('forest') 
        OR p.natural IN ('wood', 'scrub')
        OR p.boundary = 'national_park'
    )
GROUP BY 
    l.highway
ORDER BY 
    km_in_nature DESC;