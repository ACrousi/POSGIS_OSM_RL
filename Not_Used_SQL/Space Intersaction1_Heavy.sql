-- [SQL 7 - Heavy] 超重型空間切割
-- 加重版：
-- 1. 移除 BBOX：針對全台灣範圍運算。
-- 2. 增加線段類型：納入 residential (住宅區道路)，這是 OSM 中數量最多的道路類型之一。
-- 3. 增加多邊形類型：納入 farmland (農地) 與 grass (草地)，這些多邊形極碎且數量極多，與道路的交集運算量將是原本的數十倍。
-- 警告：這條 SQL 可能跑非常久 (數分鐘至數十分鐘)，是測試 Parallel Worker 與 CPU 極限的終極魔王。
SELECT 
    l.highway,
    SUM(ST_Length(ST_Intersection(l.way, p.way))) / 1000.0 AS km_in_nature
FROM 
    planet_osm_line l
JOIN 
    planet_osm_polygon p 
    ON ST_Intersects(l.way, p.way)
WHERE 
    l.highway IN ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'path', 'track')
    AND (
        p.landuse IN ('forest', 'farmland', 'grass', 'allotments') 
        OR p.natural IN ('wood', 'scrub', 'grassland')
        OR p.boundary = 'national_park'
    )
GROUP BY 
    l.highway
ORDER BY 
    l.highway;
