"""Ocean Drive, South Beach: the front buildings that fill the picture between about 6th and 9th Street (the block from 7th to 8th complete).
Sizes, heights and positions come from the map; storeys, massing and colour from the reference photographs (cache/refs/miami, for looking only).
All names and signs are invented."""
from .deco import deco_hotel
STREET = "Ocean Drive"
REMOVE = ["598ae893"]      # generated one-storey block on the pavement in front of AZALEA: the porches and terraces here take its place
def H(**k): return dict(make=deco_hotel, set_back=3.0, **k)
W = "#f7f5ee"
BUILDINGS = {
    # ---- south of 7th Street
    "dbedd132": H(name="ORIOLE", posts="square", motif="bands", porch_floor=0.42, bars=1, win_h=1.5, flood_step=2.4, storeys=3, body="#f3e4a6", trim=W, accent="#e58a4e", accent2="#f6efd2", plinth="#b9a76a", centre="plain", balcony="all", neon="#ff9a3c", flood="#32d26a",
                  font="Pacifico-Regular", menu="PAPAYA BAR", cafe=dict(awning=False, canvas="#2f6b3f", canvas2="#f0ede2", cloth="#f6f3ec")),
    "d16c383d": H(name="VESPER", motif="bands", bars=3, eyebrow=0.55, terrazzo="#b9a6b0", flood_step=4.2, flood_reach=8.0, neon_lines="#ffb347", storeys=5, floor=2.8, body="#ebe7f0", trim=W, accent="#8a78c8", accent2="#f0c75e", plinth="#8c88a0", centre="fin", neon="#c98cff", flood="#8a3cff",
                  menu="VESPER GRILL", cafe=dict(awning=True, canvas="#7c2430", cloth="#f4f1ea")),
    "5f8c64e1": H(name="SOLMARE", posts="square", porch_floor=0.7, win_w=2.2, bars=1, flood_step=2.8, storeys=5, floor=2.8, corners=[0, 2.2, 0, 0], body="#f3e7c6", trim=W, accent="#e0a03c", accent2="#3f6f9f", plinth="#a89870", centre="blade", fin="#3f6f9f", frieze=True,
                  neon="#ffb347", flood="#ff8a1e", font="BebasNeue-Regular", menu="SOL Y MAR", cafe=dict(awning=False, canvas="#e3a82b", canvas2="#f3f0e6", stripes=2.0)),
    # ---- 7th to 8th Street, the whole block
    "965c573c": H(name="CALYPSO", motif="bands", bars=3, win_w=2.0, storeys=2, ground=3.9, corners=[2.4, 0, 0, 0], body="#f5f3ec", trim=W, accent="#d8403a", accent2="#f2c230", plinth="#b0aca0", centre="blade", fin="#d8403a", frieze=True,
                  porch="terrace", neon="#ff4a3c", flood="#ff5a2a", font="Lobster-Regular", menu="CALYPSO", cafe=dict(awning=False, canvas="#c8322c", canvas2="#f3f0e6")),
    "8b2f629a": H(name="HALCYON", neon_lines="#ff5aa8", storeys=5, ground=3.95, floor=2.76, corners=[1.5, 1.5, 0, 0], centre_w=6.4, body="#f0ede3", trim=W, accent="#8fcabb", accent2="#e9a58f", plinth="#7fa39a",
                  neon="#35c8ff", flood="#2fe0a0", menu="CAFE LIMON", cafe=dict(awning=True, canvas="#f2efe6", cloth="#f6f3ec")),
    "d7845f03": H(name="LUMINA", posts="square", bars=1, eyebrow=0.9, flood_step=4.8, flood_reach=9.0, flood_power=0.8, neon_lines="#7fd0ff", storeys=3, floor=2.75, body="#eef2f4", trim=W, accent="#2e6fd0", accent2="#dfe9f5", plinth="#8090a8", centre="fin", fin="#f4f6f7", crown=1.2, fin_over=3.2,
                  neon="#3c7dff", flood="#2a5cff", font="BebasNeue-Regular", menu="BLUE HOUR", cafe=dict(awning=True, canvas="#1f4fa8", stripes=1.6, cloth="#f4f1ea")),
    "8c853fc4": H(name="TRADEWIND", motif="bands", porch_floor=0.7, win_h=1.5, flood_step=2.6, neon_lines="#ff6a3c", storeys=5, floor=2.85, body="#f6d9c2", trim=W, accent="#5bb8b0", accent2="#f7f1e3", plinth="#b89880", centre="fin", fin="#5bb8b0", centre_w=5.2, centre_cols=2,
                  neon="#ffd24a", flood="#ffa53c", menu="TRADEWIND", cafe=dict(awning=True, canvas="#2f8f88", stripes=1.4, cloth="#f6f3ec")),
    "561de5ae": H(name="AZALEA", bars=1, terrazzo="#d8b9b4", storeys=4, floor=2.9, corners=[1.2, 1.2, 0, 0], body="#f3cdd0", trim=W, accent="#f7f5ee", accent2="#7fc7c1", plinth="#b9989a", centre="blade", fin="#7fc7c1", balcony=True,
                  neon="#ff5fb4", flood="#ff3fa0", font="Pacifico-Regular", menu="AZALEA", cafe=dict(awning=False, canvas="#f3f0e8", canvas2="#f3c0c8", cloth="#f7d9dc")),
    "c3730c35": H(name="SEAGLASS", posts="square", motif="bands", bars=3, storeys=3, body="#cfe4ea", trim=W, accent="#f2a65a", accent2="#f7f5ee", plinth="#8aa3aa", centre="plain", frieze=True, balcony=True,
                  neon="#5ff0e0", flood="#22d0e0", menu="SEAGLASS", cafe=dict(awning=True, canvas="#e9b93a", cloth="#f4f1ea")),
    "faa1d5cd": H(name="NEPTUNA", bars=1, win_w=2.2, flood_step=4.0, storeys=2, ground=3.7, corners=[0, 2.2, 0, 0], body="#f4f2ea", trim=W, accent="#2f8f88", accent2="#cfe8e4", plinth="#8da39f", centre="fin", fin="#2f8f88", crown=1.0, fin_over=2.6,
                  porch="terrace", neon="#3cffb0", flood="#32d26a", font="BebasNeue-Regular", menu="NEPTUNA", cafe=dict(awning=False, canvas="#2f8f88", canvas2="#f3f0e6", stripes=2.0)),
    # ---- north of 8th Street
    "77ec44f4": H(name="CORSAIR", posts="square", eyebrow=0.5, bars=3, flood_step=2.4, storeys=2, ground=3.7, corners=[2.0, 0, 0, 0], body="#f1e9d2", trim=W, accent="#27406e", accent2="#d9c58f", plinth="#9c947c", centre="blade", fin="#27406e", frieze=True,
                  neon="#b48cff", flood="#8a3cff", menu="CORSAIR", cafe=dict(awning=True, canvas="#27406e", stripes=1.2, cloth="#f4f1ea")),
    "7c71136f": H(name="PALMETTO", motif="bands", porch_floor=0.45, win_h=1.5, storeys=3, body="#cfe8d5", trim=W, accent="#f08a6c", accent2="#f7f5ee", plinth="#8fae98", centre="fin", fin="#f08a6c", crown=1.6,
                  neon="#ff7a50", flood="#ff8a1e", font="Lobster-Regular", menu="PALMETTO", cafe=dict(awning=False, canvas="#f08a6c", canvas2="#f3f0e6")),
}
