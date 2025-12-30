-- [SQL - Super Heavy] 極限記憶體 DBSCAN
-- 加重策略：
-- 1. 點位全開：納入 amenity(設施), shop(商店), tourism(觀光) 所有類型的點位。
-- 2. 數量級：這可能包含數十萬到百萬個點。
-- 3. 演算法壓力：ST_ClusterDBSCAN 必須在記憶體中維護大量狀態。如果 work_mem 不夠，會頻繁溢出。

WITH all_points AS (
    SELECT 
        osm_id,
        way
    FROM 
        planet_osm_point
    WHERE 
        amenity IS NOT NULL 
        OR shop IS NOT NULL 
        OR tourism IS NOT NULL
        OR highway = 'bus_stop' -- 加入公車站牌，數量非常多
),
clustered AS (
    SELECT 
        osm_id,
        -- 使用標準 EPSG:3857 (Web Mercator) 進行計算
        ST_ClusterDBSCAN(
            ST_Transform(way, 3857), 
            eps := 100, 
            minpoints := 3
        ) OVER () AS cid
    FROM 
        all_points
)
SELECT 
    cid, 
    COUNT(*) AS cluster_size
FROM 
    clustered
WHERE 
    cid IS NOT NULL
GROUP BY 
    cid
ORDER BY 
    cluster_size DESC, cid ASC;
