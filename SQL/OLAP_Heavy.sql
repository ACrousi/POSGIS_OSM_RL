-- [SQL 2 - Super Heavy] 重分析：幾何複雜度分組統計
-- 加重策略：
-- 1. 運算量大增：對每一筆建築物計算 Area, Perimeter, 和 ConvexHull (凸包)。
-- 2. 隨機分組：使用 MD5(osm_id) 的前兩碼進行分組 (256組)，強迫 HashAggregate 處理分散資料。
-- 3. 全表掃描：不設任何針對性的索引條件，強迫掃描所有 Building。
SELECT 
    left(md5(osm_id::text), 2) AS id_hash_group,
    Count(*) AS total_count,
    Avg(ST_Area(way)) AS avg_area,
    Avg(ST_Perimeter(way)) AS avg_perimeter,
    -- 計算「實實比」：面積 / 凸包面積，這是一個很重的幾何計算
    Avg(ST_Area(way) / NULLIF(ST_Area(ST_ConvexHull(way)), 0)) AS avg_solidity
FROM planet_osm_polygon
WHERE building IS NOT NULL
GROUP BY 1
ORDER BY 1;
