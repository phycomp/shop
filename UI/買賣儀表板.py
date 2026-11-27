class DashboardHandler(tornado.web.RequestHandler):
    """賣家/買家儀表板"""
    @tornado.web.authenticated
    async def get(self):
        user = self.current_user
        
        # 統計數據
        stats = {
            'sales': await self._get_sales_stats(user.id),
            'orders': await self._get_order_stats(user.id),
            't_coin': await self._get_tcoin_stats(user.id),
            'referrals': await self._get_referral_stats(user.id)
        }
        
        # 待處理事項
        pending_actions = await self._get_pending_actions(user.id)
        
        # AI推薦洞察
        insights = await self.analytics_service.get_personalized_insights(user.id)
        
        self.render("dashboard.html",
                   user=user,
                   stats=stats,
                   pending=pending_actions,
                   insights=insights,
                   faith_badge=self._get_faith_badge_html(user))
