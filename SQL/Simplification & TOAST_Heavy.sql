-- [High Load] TOAST Decompression & Simplification
-- 加重版：
-- 1. 條件放寬：增加 admin_level 8 (鄉鎮市區界)，數量大幅增加
-- 2. 移除 LIMIT：處理所有符合條件的幾何
-- 3. 精細度提高：Simplify 參數從 100 降為 10，保留更多頂點，運算更重
SELECT 
    osm_id, 
    name, 
    ST_NPoints(way) AS original_points,
    ST_NPoints(ST_SimplifyPreserveTopology(way, 10.0)) AS simplified_points, 
    ST_Area(way) AS area
FROM planet_osm_polygon
WHERE 
    (admin_level IN ('2', '4', '6', '8') 
    OR "natural" = 'coastline')
    AND ST_NPoints(way) > 500 -- 確保只處理有一定複雜度的圖形
ORDER BY ST_NPoints(way) DESC, osm_id ASC;
