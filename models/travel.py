"""Travel planning helpers."""

from models.db import get_conn, row_to_dict


def seed_spots():
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) c FROM travel_spots").fetchone()["c"]
    if n == 0:
        spots = [
            (
                "大甲鎮瀾宮",
                "temple",
                "媽祖信仰中心，年度遶境盛事",
                24.346,
                120.621,
                "台中市大甲區",
            ),
            (
                "龍山寺",
                "temple",
                "台北萬華古剎，宗教文化地標",
                25.037,
                121.499,
                "台北市萬華區",
            ),
            (
                "太魯閣國家公園",
                "scenic",
                "峽谷地形，自然奇觀",
                24.156,
                121.491,
                "花蓮縣秀林鄉",
            ),
            (
                "阿里山",
                "scenic",
                "日出雲海，森林鐵路",
                23.511,
                120.803,
                "嘉義縣阿里山鄉",
            ),
            ("素善齋", "restaurant_veg", "創意素食料理", 25.04, 121.51, "台北市中正區"),
            ("寬心園", "restaurant_veg", "精緻蔬食套餐", 25.05, 121.52, "台北市中山區"),
        ]
        conn.executemany(
            "INSERT INTO travel_spots (name,spot_type,description,lat,lng,address) VALUES (?,?,?,?,?,?)",
            spots,
        )
        conn.commit()
    conn.close()


def list_spots(spot_type=None):
    conn = get_conn()
    if spot_type:
        rows = conn.execute(
            "SELECT * FROM travel_spots WHERE spot_type=?", (spot_type,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM travel_spots").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def create_itinerary(user_id, title, spot_ids):
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO itineraries (user_id,title,spot_ids) VALUES (?,?,?)",
        (user_id, title, ",".join(str(x) for x in spot_ids)),
    )
    conn.commit()
    iid = cur.lastrowid
    conn.close()
    return iid


def get_itinerary(iid):
    conn = get_conn()
    row = conn.execute("SELECT * FROM itineraries WHERE id=?", (iid,)).fetchone()
    conn.close()
    return row_to_dict(row)
