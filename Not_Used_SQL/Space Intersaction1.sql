-- max_parallel_workers_per_gather（是否啟動多核心）、jit、work_mem。
-- 優化 Parallel Query (平行運算) 和 JIT (即時編譯)
-- 空間切割（Intersection)
-- 邏輯： 區域內大部分面積是森林或自然保留區（幾何形狀非常複雜）。計算區域內所有的「道路」中有多少長度是位於「森林」或「自然保護區」內的。
-- 為什麼慢： 森林的多邊形通常包含數萬個節點，與數十萬條道路進行空間切割（Intersection）運算量極大。

WITH center AS (
    -- 隨機選一個國家公園或森林作為中心點
    SELECT way FROM planet_osm_polygon 
    WHERE boundary = 'national_park' OR landuse = 'forest' 
    ORDER BY osm_id DESC LIMIT 1
)
SELECT 
    l.highway,
    SUM(ST_Length(ST_Intersection(l.way, p.way))) / 1000.0 AS km_in_nature
FROM 
    planet_osm_line l
JOIN 
    planet_osm_polygon p 
    ON ST_Intersects(l.way, p.way)
CROSS JOIN 
    center c
WHERE 
    l.highway IN ('primary', 'secondary', 'tertiary', 'path', 'track') -- 包含主要道路與山徑
    AND (
        p.landuse IN ('forest') 
        OR p.natural IN ('wood', 'scrub')
        OR p.boundary = 'national_park'
    )
    -- 確保只算中心點周圍 50km x 50km 範圍 (ST_Expand 25000)
    AND l.way && ST_Expand(c.way, 25000)
GROUP BY 
    l.highway;