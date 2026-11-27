### 四、區塊鏈存證與智能合約系統


# blockchain/ledger.py
from web3 import Web3
from eth_account import Account
import json
import hashlib
from typing import Dict, List

class BlockchainLedger:
    """
    私有聯盟鏈存證系統 - 用於交易不可篡改記錄
    """
    
    def __init__(self):
        # 連接至私有PoA鏈 (Proof of Authority)
        self.w3 = Web3(Web3.HTTPProvider('https://private-chain.qiancheng.mall:8545'))
        
        # 平台主帳戶
        self.platform_account = Account.from_key('PLATFORM_PRIVATE_KEY')
        
        # 智能合約ABI
        self.contract_abi = json.loads('''[
            {
                "inputs": [{"name": "txHash", "type": "string"}, {"name": "dataHash", "type": "bytes32"}],
                "name": "recordTransaction",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [{"name": "txHash", "type": "string"}],
                "name": "getTransaction",
                "outputs": [{"name": "", "type": "bytes32"}, {"name": "", "type": "uint256"}, {"name": "", "type": "address"}],
                "stateMutability": "view",
                "type": "function"
            }
        ]''')
        
        self.contract_address = '0x...'  # 部署後的合約地址
        self.contract = self.w3.eth.contract(
            address=self.contract_address,
            abi=self.contract_abi
        )
    
    async def record_transaction(self, transaction_data: Dict) -> str:
        """
        將交易雜湊寫入區塊鏈，確保不可篡改
        """
        # 生成交易資料雜湊
        data_string = json.dumps(transaction_data, sort_keys=True)
        data_hash = hashlib.sha256(data_string.encode()).hexdigest()
        bytes32_hash = '0x' + data_hash[:64]
        
        # 建立交易
        tx_hash = transaction_data['tx_id']
        
        # 發送交易至智能合約
        txn = self.contract.functions.recordTransaction(
            tx_hash,
            bytes32_hash
        ).buildTransaction({
            'from': self.platform_account.address,
            'nonce': self.w3.eth.get_transaction_count(self.platform_account.address),
            'gas': 200000,
            'gasPrice': self.w3.toWei('0', 'gwei')  # 私有鏈免Gas
        })
        
        signed_txn = self.w3.eth.account.sign_transaction(txn, self.platform_account.key)
        tx_receipt = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
        
        return {
            'blockchain_tx_hash': tx_receipt.hex(),
            'data_hash': data_hash,
            'block_number': self.w3.eth.get_transaction(tx_receipt).blockNumber,
            'timestamp': self.w3.eth.get_block('latest').timestamp
        }
    
    async def verify_transaction_integrity(self, tx_id: str, original_data: Dict) -> bool:
        """
        驗證交易資料是否被篡改
        """
        # 從區塊鏈取得存證
        stored_hash, timestamp, recorder = self.contract.functions.getTransaction(tx_id).call()
        
        # 重新計算雜湊
        current_hash = hashlib.sha256(json.dumps(original_data, sort_keys=True).encode()).hexdigest()
        current_bytes32 = '0x' + current_hash[:64]
        
        return stored_hash == current_bytes32
    
    async def get_transaction_history(self, tx_id: str) -> List[Dict]:
        """
        取得交易完整歷史鏈 (包含所有狀態變更)
        """
        # 查詢事件日誌
        event_filter = self.contract.events.TransactionUpdated.createFilter(
            fromBlock=0,
            argument_filters={'txHash': tx_id}
        )
        
        events = event_filter.get_all_entries()
        history = []
        
        for event in events:
            history.append({
                'block_number': event.blockNumber,
                'timestamp': self.w3.eth.get_block(event.blockNumber).timestamp,
                'updater': event.args.updater,
                'action': event.args.action,
                'data_hash': event.args.dataHash.hex()
            })
        
        return history

# 智能合約 Solidity 程式碼 (部署於私有鏈)
"""
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract QianChengLedger {
    struct TransactionRecord {
        bytes32 dataHash;
        uint256 timestamp;
        address recorder;
        bool exists;
    }
    
    struct EscrowContract {
        address buyer;
        address seller;
        uint256 amount;
        uint8 status; // 0: created, 1: shipped, 2: received, 3: completed, 4: disputed, 5: refunded
        uint256 createdAt;
        uint256 autoReleaseTime;
    }
    
    mapping(string => TransactionRecord) public transactions;
    mapping(string => EscrowContract) public escrows;
    
    event TransactionRecorded(string indexed txHash, bytes32 dataHash, uint256 timestamp);
    event TransactionUpdated(string indexed txHash, string action, address updater);
    event EscrowCreated(string indexed escrowId, address buyer, address seller, uint256 amount);
    event EscrowStatusChanged(string indexed escrowId, uint8 newStatus);
    
    address public platform;
    
    modifier onlyPlatform() {
        require(msg.sender == platform, "Only platform can call");
        _;
    }
    
    constructor() {
        platform = msg.sender;
    }
    
    function recordTransaction(string memory txHash, bytes32 dataHash) public onlyPlatform {
        require(!transactions[txHash].exists, "Transaction already exists");
        
        transactions[txHash] = TransactionRecord({
            dataHash: dataHash,
            timestamp: block.timestamp,
            recorder: msg.sender,
            exists: true
        });
        
        emit TransactionRecorded(txHash, dataHash, block.timestamp);
    }
    
    function createEscrow(
        string memory escrowId,
        address buyer,
        address seller,
        uint256 amount,
        uint256 autoReleaseDays
    ) public onlyPlatform {
        escrows[escrowId] = EscrowContract({
            buyer: buyer,
            seller: seller,
            amount: amount,
            status: 0,
            createdAt: block.timestamp,
            autoReleaseTime: block.timestamp + (autoReleaseDays * 1 days)
        });
        
        emit EscrowCreated(escrowId, buyer, seller, amount);
    }
    
    function updateEscrowStatus(string memory escrowId, uint8 newStatus) public onlyPlatform {
        require(escrows[escrowId].status != 5, "Escrow already finalized");
        escrows[escrowId].status = newStatus;
        emit EscrowStatusChanged(escrowId, newStatus);
    }
    
    function autoRelease(string memory escrowId) public {
        EscrowContract storage escrow = escrows[escrowId];
        require(block.timestamp >= escrow.autoReleaseTime, "Auto-release time not reached");
        require(escrow.status == 1, "Invalid status for auto-release");
        
        escrow.status = 3; // completed
        emit EscrowStatusChanged(escrowId, 3);
    }
}
"""
