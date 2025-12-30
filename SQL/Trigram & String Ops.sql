-- 找出全台灣所有名稱看起來像 "McDonalds" 但拼法可能有誤的地點
-- 這會對數十萬筆字串進行 Levenshtein 距離計算，非常吃 CPU
-- 測試領域： CPU (String processing), JIT, Parallelism 
-- 情境： 處理髒亂的資料。在 OSM 中搜尋路名或地點時，使用者輸入的可能有錯字。我們使用 Levenshtein Distance（編輯距離）或 Trigram 相似度來進行全表模糊搜尋。 
-- 為什麼適合 RL： 字串處理是 CPU 密集型操作。這條 SQL 幾乎無法使用標準 B-Tree 索引，強迫進行大量運算。這能測試 RL 是否會開啟 JIT (Just-In-Time) 編譯來加速表達式計算。
SELECT 
    osm_id, 
    name, 
    amenity,
    levenshtein(name, 'McDonalds') AS diff_score
FROM planet_osm_point
WHERE 
    name IS NOT NULL
    AND amenity IS NOT NULL
    -- 粗篩：長度差不多才算，避免對不相關的字串做昂貴運算
    AND length(name) BETWEEN 7 AND 12
    -- 找出編輯距離小於 3 的結果
    AND levenshtein(name, 'McDonalds') < 4
ORDER BY diff_score ASC, osm_id ASC;