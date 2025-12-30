-- [SQL 8 - Heavy] 暴力 CPU 字串運算
-- 加重版：
-- 1. 移除 `length` 與 `amenity` 篩選：對包含 'Micro' 子字串的所有名稱 (不論長短) 與 'Microsoft' 做全字串 Levenshtein 距離計算。
-- 2. 或者，更暴力一點：直接對 planet_osm_point 中所有有名字的點進行運算 (如果不加任何 WHERE 濾波可能會跑太久，這裡此處稍微放寬濾波)。
-- 3. 強迫進行大量的 CPU 運算，這是測試 JIT Expression Compilation 效能的最佳場景。
SELECT 
    osm_id, 
    name, 
    amenity,
    -- 增加運算複雜度：計算與兩個不同字串的距離總和
    levenshtein(name, 'McDonalds') + levenshtein(name, 'Kentucky Fried Chicken') AS diff_score_sum
FROM planet_osm_point
WHERE 
    name IS NOT NULL
    -- 移除長度限制，只保留一個極寬鬆的子字串過濾以確保不會掃描整張表幾千萬筆 (那樣會跑幾小時)，
    -- 但這已經足夠讓數十萬筆資料進入 CPU 運算了。
    -- 如果想更重，可以把下方這行註解掉。
    -- AND name ILIKE '%M%' 
ORDER BY diff_score_sum ASC, osm_id ASC
LIMIT 1000;
