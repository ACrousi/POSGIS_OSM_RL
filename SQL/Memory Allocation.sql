-- 優化 Memory Allocation (記憶體分配)
-- 邏輯： 使用 DBSCAN 密度分群演算法，將全區域的「餐飲店（Restaurant/Cafe）」依照地理位置分群。這可以用來分析商圈。 
-- 為什麼慢： ST_ClusterDBSCAN 需要將大量的點資料載入記憶體進行視窗函數（Window Function）運算。如果 work_mem 太小，Postgres 必須頻繁地將資料寫入暫存磁碟（Temp Disk Write），效能會呈指數級下降。
-- work_mem（直接決定是否溢出到 Disk）、hash_mem_multiplier (PG 13+)。
WITH clustered_points AS (
    SELECT 
        osm_id,
        name,
        way,
        -- 使用標準 EPSG:3857 (Web Mercator) 進行計算，單位為公尺
        ST_ClusterDBSCAN(
            ST_Transform(way, 3857), 
            eps := 500, 
            minpoints := 5
        ) OVER () AS cid
    FROM 
        planet_osm_point
    WHERE 
        amenity IN ('restaurant', 'cafe', 'fast_food')
        -- 建議加上範圍過濾，只抓台灣範圍，避免數據過大跑太久
        -- AND ST_DWithin(way, ST_Transform(ST_SetSRID(ST_MakePoint(121, 23.5), 4326), 3857), 400000) 
)
SELECT 
    cid, 
    COUNT(*) AS shop_count,
    -- 轉回 4326 (經緯度) 以便在地圖軟體上查看，或者保持原樣
    ST_AsText(ST_Transform(ST_Centroid(ST_Collect(way)), 4326)) AS center_point_wgs84
FROM 
    clustered_points
WHERE 
    cid IS NOT NULL
GROUP BY 
     cid
 ORDER BY 
     shop_count DESC, cid ASC;