# WenJing（问荆）— 加密配置文件（autoTrade.json）读写
# Copyright (C) 2026 CcKash
#

import base64
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


# 配置文件引擎类
class config_BASE():
    """负责加密配置文件的加载、解密与保存。"""

    def __init__(self, cfg_path=None):
        '''
        初始化配置文件路径及加密格式参数。

        :param cfg_path: 配置文件路径；省略时使用当前模块目录下的 autoTrade.json。
        '''
        # 实例状态
        self._lastPassword = None
        self._magicV1 = b"ATENC1"
        self._saltLen = 16
        self._pbkdf2Iterations = 480000
        # 若配置文件路径为空，则使用默认路径
        if cfg_path is None:
            base_dir = Path(__file__).resolve().parent
            self.cfg_path = base_dir / "autoTrade.json"
        else:
            self.cfg_path = Path(cfg_path)

    # ============ 辅助函数 ============
    # 从口令与盐派生 Fernet 密钥
    def _deriveFernetKey(self, password, salt):
        '''
        使用 PBKDF2-HMAC-SHA256 根据口令和盐派生 Fernet 密钥。

        :param password: 口令
        :param salt: 随机盐字节串
        :return: Fernet 所需的 URL-safe Base64 编码密钥
        '''
        # 创建 PBKDF2 对象
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=self._pbkdf2Iterations,
        )
        # 派生 Fernet 密钥
        return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))
    # 判断指定路径是否为 v1 密文文件
    def _isEncryptedFile(self, cfg_path=None):
        '''
        判断指定文件是否包含 WenJing v1 加密格式的标识头。

        :param cfg_path: 配置文件路径
        :return: 文件存在且标识头匹配时为 True，否则为 False
        '''
        # 获取配置文件路径
        path = Path(cfg_path) if cfg_path is not None else self.cfg_path
        if not path.is_file():
            return False
        try:
            with path.open("rb") as f:
                head = f.read(len(self._magicV1))
            return head == self._magicV1
        except OSError:
            return False
    # ============ 主要函数 ============
    # 加载配置
    def load(self, password, cfg_path=None):
        '''
        校验并解密配置文件，将 UTF-8 JSON 内容解析为配置字典。
        
        :param password: 口令
        :param cfg_path: 配置文件路径；省略时使用实例绑定的路径
        :return: 解密并解析后的配置对象
        :raises FileNotFoundError: 配置文件不存在时抛出
        :raises ValueError: 口令为空、文件格式无效、解密失败或 JSON 无效时抛出
        '''
        # 校验口令（去除粘贴/终端带入的换行，避免误派生密钥）
        if password is None:
            raise ValueError("load requires a non-empty password")
        password = str(password).strip("\r\n\t ")
        if password == "":
            raise ValueError("load requires a non-empty password")
        # 获取配置文件路径
        path = Path(cfg_path) if cfg_path is not None else self.cfg_path
        # 校验配置文件是否存在
        if not path.is_file():
            raise FileNotFoundError(f"Config file not found: {path}")
        # 校验配置文件是否为 v1 加密格式
        if not self._isEncryptedFile(path):
            raise ValueError(
                "autoTrade.json must be v1 encrypted format (bad magic header or corrupted file)"
            )

        # 读取配置文件
        raw = path.read_bytes()
        # 校验配置文件长度
        if len(raw) < len(self._magicV1) + self._saltLen + 1:
            raise ValueError("Encrypted config blob is too short or corrupted")
        salt = raw[len(self._magicV1) : len(self._magicV1) + self._saltLen]
        token = raw[len(self._magicV1) + self._saltLen :]
        key = self._deriveFernetKey(password, salt)
        fernet = Fernet(key)
        # 解密配置文件
        try:
            plain_bytes = fernet.decrypt(token)
        except InvalidToken:
            raise ValueError("Decryption failed: wrong password or corrupted autoTrade.json")
        try:
            text = plain_bytes.decode("utf-8")
            data = json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(f"Decrypted content is not valid JSON: {e}") from e
        self._lastPassword = password
        return data
    # 将配置字典加密写入磁盘
    def saveEncrypted(self, data, password, cfg_path=None):
        '''
        将配置对象序列化为 JSON、加密后写入指定文件。
        
        :param data: 配置字典
        :param password: 口令
        :param cfg_path: 配置文件路径；省略时使用实例绑定的路径
        :return: 写入成功时返回 True
        :raises ValueError: 口令为空时抛出
        '''
        # 校验口令
        if password is None or str(password).strip("\r\n\t ") == "":
            raise ValueError("saveEncrypted requires a non-empty password")
        path = Path(cfg_path) if cfg_path is not None else self.cfg_path
        password = str(password).strip("\r\n\t ")
        salt = os.urandom(self._saltLen)
        key = self._deriveFernetKey(password, salt)
        fernet = Fernet(key)
        text = json.dumps(data, indent=2, ensure_ascii=False)
        token = fernet.encrypt(text.encode("utf-8"))
        blob = self._magicV1 + salt + token
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        return True
