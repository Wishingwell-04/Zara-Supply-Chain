#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

Created on Sat Apr 12 14:10:07 2025

@author: XL.Y (Lead Analyst & Data Designer)
@companion: S.Z (Technical Implementation & Code Support)

"""

#zara_subsidiaries_map import
import pandas as pd
from geopy.geocoders import Nominatim
import plotly.express as px
import plotly.io as pio
import time
import os

# 设置浏览器输出
pio.renderers.default = 'browser'

# ========== 读取文件 ==========
df = pd.read_excel("/Users/ling/Desktop/Master of International Business/2025 S1/MGMT90026/Assignment/Analysis/Zara_python.xlsx")
df[['City', 'Country']] = df['Location'].str.split(' - ', expand=True)

# ========== 修正城市和国家 ==========
def clean_location(city, country):
    country = str(country).strip() if pd.notna(country) else ""
    if city == "Pristina":
        return "Pristina", "Kosovo"
    if "Mainland China" in country or city in ["Shanghai", "Beijing"]:
        return city, "China"
    if country in ["UK"]:
        return city, "United Kingdom"
    if country in ["USA"]:
        return city, "United States"
    if city == "Copenhaguen":
        return "Copenhagen", "Denmark"
    if country == "Hong Kong SAR":
        return city, "China"
    if country == "Macao SAR":
        return city, "China"
    if country == "Taiwan, China":
        return city, "Taiwan"
    return city, country

df[['City', 'Country']] = df.apply(lambda row: pd.Series(clean_location(row['City'], row['Country'])), axis=1)

manual_coords = {
    ("Beijing", "China"): (39.9042, 116.4074),
    ("Shanghai", "China"): (31.2304, 121.4737),
}

df['Latitude'] = None
df['Longitude'] = None

for index, row in df.iterrows():
    key = (row['City'], row['Country'])
    if key in manual_coords:
        df.at[index, 'Latitude'] = manual_coords[key][0]
        df.at[index, 'Longitude'] = manual_coords[key][1]

# ========== 只取 City + Country 组合唯一值 ==========
locations_df = df[['City', 'Country']].dropna().drop_duplicates().reset_index(drop=True)

# ========== 检查是否已有缓存 ==========
cache_file = "/Users/ling/Desktop/location_cache.csv"
if os.path.exists(cache_file):
    cache = pd.read_csv(cache_file)
else:
    cache = pd.DataFrame(columns=['City', 'Country', 'Latitude', 'Longitude'])

# 初始化地理编码器
geolocator = Nominatim(user_agent="zara_geo")

# 查询未缓存的地理位置
new_rows = []
for _, row in locations_df.iterrows():
    city, country = row['City'], row['Country']
    if not ((cache['City'] == city) & (cache['Country'] == country)).any():
        try:
            location = geolocator.geocode(f"{city}, {country}")
            if location:
                lat, lon = location.latitude, location.longitude
                new_rows.append({'City': city, 'Country': country, 'Latitude': lat, 'Longitude': lon})
                print(f"成功获取：{city}, {country} → {lat}, {lon}")
            else:
                new_rows.append({'City': city, 'Country': country, 'Latitude': None, 'Longitude': None})
                print(f"失败：{city}, {country}")
        except Exception as e:
            print(f"错误：{city}, {country}, {e}")
            new_rows.append({'City': city, 'Country': country, 'Latitude': None, 'Longitude': None})
        time.sleep(1)  # 防IP封锁

# 更新缓存
if new_rows:
    new_df = pd.DataFrame(new_rows)
    cache = pd.concat([cache, new_df], ignore_index=True)
    cache.to_csv(cache_file, index=False)

# ========== 合并地理坐标 ==========

# 合并缓存坐标到新列，避免覆盖手动值
df = pd.merge(df, cache, on=['City', 'Country'], how='left', suffixes=('', '_cache'))

# 仅原值为空使用缓存坐标
df['Latitude'] = df['Latitude'].combine_first(df['Latitude_cache'])
df['Longitude'] = df['Longitude'].combine_first(df['Longitude_cache'])

map_df = df.dropna(subset=['Latitude', 'Longitude', 'Line of business'])
import math
import random
from collections import defaultdict

# 抖动参数设置
radius = 0.15  # 抖动半径（约等于 x km）
angle_base = 36  # 分段角度，提高分辨率
coord_counter = defaultdict(int)

jittered_lat = []
jittered_lon = []

for lat, lon in zip(map_df['Latitude'], map_df['Longitude']):
    key = (round(lat, 4), round(lon, 4))  # 四舍五入减少浮点误差影响
    index = coord_counter[key]
    coord_counter[key] += 1

    angle = (2 * math.pi / angle_base) * index
    rand_radius = radius * (0.9 + 0.4 * random.random())  # 在 ±10% 范围内波动
    jitter_lat = lat + rand_radius * math.sin(angle)
    jitter_lon = lon + rand_radius * math.cos(angle)

    jittered_lat.append(jitter_lat)
    jittered_lon.append(jitter_lon)

map_df['Jittered_Lat'] = jittered_lat
map_df['Jittered_Lon'] = jittered_lon

# 全码hover自定义信息
map_df['hover_info'] = (
    '<b>' + map_df['City'] + ', ' + map_df['Country'] + '</b> — ' + map_df['Company'] +
    ' (' + map_df['Line of business'] + ')' +
    '<br><b>Concept:</b> ' + map_df['Concept'].fillna("N/A") +
    '<br><b>Consolidation:</b> ' + map_df['Consolidation method'].fillna("N/A")
)


# ========== 画图1 ==========
fig = px.scatter_geo(
    map_df,
    lat='Jittered_Lat',
    lon='Jittered_Lon',
    text='Company',
    color='Line of business',
    size='Effective % of ownership',
    size_max=20,
    hover_name='hover_info',
    hover_data={
        'Effective % of ownership': True,
        'Line of business': True,
        'Company': False,
        'Jittered_Lat': False,
        'Jittered_Lon': False,
    },
    title='Zara Subsidiaries by Line of Business',
    projection='natural earth'
)

fig.update_traces(marker=dict(size=8))
pio.renderers.default = 'browser'
fig.show()
fig.write_html("/Users/ling/Desktop/Master of International Business/2025 S1/MGMT90026/Assignment/Analysis/zara_subsidiaries_map.html")

#zara_supply_chain_map import
from geopy.distance import geodesic
import plotly.graph_objects as go
import plotly.express as px

# --------- 提取关键节点（含抖动坐标） ---------
design_df = map_df[map_df['Line of business'] == 'Design']
buyer_df = map_df[map_df['Line of business'] == 'Buyer']
manu_df = map_df[map_df['Line of business'] == 'Textile Manufacturing']
logi_df = map_df[map_df['Line of business'] == 'Logistics']
retail_df = map_df[map_df['Line of business'] == 'Retail sales']

# --------- 函数定义区 ---------
def connect_nodes(from_df, to_df, color, label, opacity=0.5):
    lines = []
    first = True
    for _, from_row in from_df.iterrows():
        for _, to_row in to_df.iterrows():
            lines.append(go.Scattergeo(
                lon=[from_row['Jittered_Lon'], to_row['Jittered_Lon']],
                lat=[from_row['Jittered_Lat'], to_row['Jittered_Lat']],
                mode='lines',
                line=dict(width=1.5, color=color),
                opacity=opacity,
                name=label,
                legendgroup=label,
                showlegend=first,
                hoverinfo='text',
                text=f"{from_row['Company']} → {to_row['Company']}"
            ))
            first = False
    return lines

def connect_nearby_nodes(from_df, to_df, max_distance_km, color, label, opacity=0.5):
    lines = []
    connected_ids = set()
    first = True
    for _, from_row in from_df.iterrows():
        for _, to_row in to_df.iterrows():
            d = geodesic((from_row['Latitude'], from_row['Longitude']),
                         (to_row['Latitude'], to_row['Longitude'])).km
            if d <= max_distance_km:
                lines.append(go.Scattergeo(
                    lon=[from_row['Jittered_Lon'], to_row['Jittered_Lon']],
                    lat=[from_row['Jittered_Lat'], to_row['Jittered_Lat']],
                    mode='lines',
                    line=dict(width=1.5, color=color),
                    opacity=opacity,
                    name=label,
                    legendgroup=label,
                    showlegend=first,
                    hoverinfo='text',
                    text=f"{from_row['Company']} → {to_row['Company']} ({d:.1f} km)"
                ))
                first = False
                connected_ids.add(to_row['Company'])
    return lines, connected_ids

# --------- 1. Design → Buyer ---------
lines = []
lines += connect_nodes(design_df, buyer_df, 'red', 'Design → Buyer', opacity=1.0)

# --------- 2. Buyer → Manufacturer ---------
lines += connect_nodes(buyer_df, manu_df, 'purple', 'Buyer → Manufacturer', opacity=1.0)

# --------- 3. Manufacturer → Logistics ---------
lines += connect_nodes(manu_df, logi_df, 'green', 'Manufacturer → Logistics', opacity=1.0)

# --------- 4. Logistics → Retail ---------

#Zara Home Logística → Zara Home Retail
zarahome_retail_df = retail_df[retail_df['Company'].str.contains("Zara Home", case=False, na=False)]
zarahome_logi_df = logi_df[logi_df['Company'] == "Zara Home Logística, S.A."]

if not zarahome_logi_df.empty and not zarahome_retail_df.empty:
    lines += connect_nodes(zarahome_logi_df, zarahome_retail_df, 'lightblue', 'Zara Home Logistics → Zara Home Retail', opacity=0.9)

amsterdam_preferred_countries = [
    "Netherlands", "Belgium", "Luxembourg", "Germany",
    "UK", "Denmark", "Sweden", "Finland", "France"
]
amsterdam_preferred_countries = [c.lower() for c in amsterdam_preferred_countries]

forced_first = True

for _, retail_row in retail_df.iterrows():
    if pd.isna(retail_row['Latitude']) or pd.isna(retail_row['Longitude']):
        continue  # 跳过缺失坐标

    concept = str(retail_row['Concept']).strip().lower() if pd.notna(retail_row['Concept']) else ""
    retail_country = str(retail_row['Country']).strip().lower()
    min_dist = float('inf')
    nearest_logi = None

    # ---------- 逻辑判断优先级 ----------
    if concept == "zara home":
        logi_candidates = logi_df[logi_df['Company'].str.lower().str.strip() == "zara home logistica, s.a."]
    elif retail_country == "mexico":
        logi_candidates = logi_df[logi_df['Company'].str.lower().str.strip() == "nueva comercializadora global xxi, s.a. de c.v."]
    else:
        # 保留阿姆斯特丹只服务九国
        def is_valid_logistics(logi_row):
            company = str(logi_row['Company']).lower().strip()
            if company == "lelystad platform, b.v.":
                return retail_country in amsterdam_preferred_countries
            if company in [
                "zara home logistica, s.a.",
                "nueva comercializadora global xxi, s.a. de c.v.",
                "plataforma logística meco, s.a."
            ]:
                return False
            return True  # 其他物流点无限制

        logi_candidates = logi_df[logi_df.apply(is_valid_logistics, axis=1)]

    if logi_candidates.empty:
        continue  # 无候选物流

    for _, logi_row in logi_candidates.iterrows():
        d = geodesic(
            (retail_row['Latitude'], retail_row['Longitude']),
            (logi_row['Latitude'], logi_row['Longitude'])
        ).km
        if d < min_dist:
            min_dist = d
            nearest_logi = logi_row

    if nearest_logi is not None:
        lines.append(go.Scattergeo(
            lon=[nearest_logi['Jittered_Lon'], retail_row['Jittered_Lon']],
            lat=[nearest_logi['Jittered_Lat'], retail_row['Jittered_Lat']],
            mode='lines',
            line=dict(width=1.5, color='blue', dash='solid' if min_dist <= 8000 else 'dot'),
            opacity=0.3 if min_dist <= 8000 else 0.15,
            name='Logistics → Retail',
            legendgroup='Logistics → Retail',
            showlegend=forced_first,
            hoverinfo='text',
            text=f"{nearest_logi['Company']} → {retail_row['Company']} ({min_dist:.1f} km)"
        ))
        forced_first = False
        
# --------- 5. 显示节点（用抖动点） ---------
nodes_df = map_df[map_df['Line of business'].isin([
    'Design', 'Buyer', 'Textile Manufacturing', 'Logistics', 'Retail sales'
])]

scatter = px.scatter_geo(
    nodes_df,
    lat='Jittered_Lat',
    lon='Jittered_Lon',
    color='Line of business',
    hover_name='Company',
    size='Effective % of ownership',
    title='Zara Supply Chain (with Legend Filtering)',
    projection='equirectangular'
)

for trace in scatter.data:
    trace.legendgroup = trace.name
    trace.showlegend = True

for i, trace in enumerate(scatter.data):
    company_names = nodes_df[nodes_df['Line of business'] == trace.name]['hover_info'].tolist()
    scatter.data[i].hovertext = company_names
    scatter.data[i].hoverinfo = 'text'

# ========== 画图2 ==========
fig2 = go.Figure(data=lines + list(scatter.data))
fig2.update_layout(
    title='Zara Global Supply Chain: Interactive Filtering & Jittered Mapping',
    showlegend=True
)
fig2.show()
fig2.write_html("/Users/ling/Desktop/Master of International Business/2025 S1/MGMT90026/Assignment/Analysis/zara_supply_chain_map.html")