SELECT l.from_hub, l.to_hub, l.carrier, l.standard_h,
       ROUND(l.standard_h * f.factor, 1) AS recent_avg_h, ROUND(f.factor, 2) AS pace_vs_standard,
       (SELECT COUNT(*) FROM status st WHERE st.now_doing = 'linehaul'
          AND st.now_at = l.from_hub || '-' || l.to_hub) AS on_road_now
FROM lanes l JOIN lane_factor f ON f.from_hub = l.from_hub AND f.to_hub = l.to_hub
ORDER BY pace_vs_standard DESC, l.from_hub, l.to_hub
