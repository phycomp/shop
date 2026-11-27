"""Travel handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.travel import list_spots, create_itinerary, get_itinerary


class TravelHandler(BaseHandler):
    def get(self):
        spot_type = self.get_argument("type", None)
        spots = list_spots(spot_type)
        self.render_page("travel.html", spots=spots, spot_type=spot_type)


class ItineraryCreateHandler(BaseHandler):
    @tornado.web.authenticated
    def post(self):
        title = self.get_argument("title", "我的行程")
        ids = self.get_arguments("spot_id")
        iid = create_itinerary(self.current_user["id"], title, ids)
        self.add_flash("行程已建立", "success")
        self.redirect(f"/travel/itinerary/{iid}")


class ItineraryDetailHandler(BaseHandler):
    def get(self, iid):
        it = get_itinerary(int(iid))
        from models.travel import list_spots

        all_spots = {s["id"]: s for s in list_spots()}
        spots = [
            all_spots[int(x)]
            for x in (it["spot_ids"] or "").split(",")
            if x.strip().isdigit() and int(x) in all_spots
        ]
        self.render_page("itinerary.html", itinerary=it, spots=spots)
