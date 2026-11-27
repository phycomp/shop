# 組件示例：T幣錢包即時顯示
class TCoinWalletModule(tornado.web.UIModule):
    def render(self, user):
        return f'''
        <div class="t-coin-wallet" id="tCoinWallet" data-user-id="{user.id}">
            <div class="wallet-header">
                <span class="coin-icon">🪙</span>
                <span class="balance" id="tCoinBalance">{user.t_coin_balance:,}</span>
                <span class="currency-label">T幣</span>
            </div>
            <div class="wallet-actions">
                <button class="btn-earn" onclick="showEarnModal()">賺取T幣</button>
                <button class="btn-use" onclick="showUseModal()">使用T幣</button>
                <button class="btn-history" onclick="showHistory()">交易紀錄</button>
            </div>
            <div class="wallet-stats">
                <div class="stat">
                    <span class="label">本月獲得</span>
                    <span class="value" id="monthlyEarned">+{user.t_coin_earned_this_month:,}</span>
                </div>
                <div class="stat">
                    <span class="label">信譽等級</span>
                    <span class="value">{user.reputation_tier}</span>
                </div>
            </div>
            <!-- WebSocket即時更新 -->
            <script>
                const ws = new WebSocket('wss://qiancheng.mall/ws/tcoin/{user.id}');
                ws.onmessage = function(event) {{
                    const data = JSON.parse(event.data);
                    document.getElementById('tCoinBalance').innerText = data.balance.toLocaleString();
                    document.getElementById('monthlyEarned').innerText = '+' + data.monthly_earned.toLocaleString();
                }};
            </script>
        </div>
        '''


