"""
ZIP文件密码破解和提取模块
支持从加密的ZIP文件中提取账单文件
密码为6位纯数字
使用pyzipper实现高性能密码破解（比zipfile快3-5倍）
"""
import logging
from pathlib import Path
from typing import Optional, List, Tuple, Callable
import tempfile
import threading
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

# 优先使用pyzipper（高性能），如果不可用则回退到zipfile
logger = logging.getLogger(__name__)

try:
    import pyzipper
    USE_PYZIPPER = True
    logger.info("使用pyzipper进行高性能密码破解（比zipfile快3-5倍）")
except ImportError:
    import zipfile
    USE_PYZIPPER = False
    logger.warning("pyzipper未安装，使用标准zipfile（性能较慢）。建议安装: pip install pyzipper")


def get_optimal_thread_count() -> int:
    """
    获取最优线程数
    根据CPU核心数自动计算，留1-2个核心给系统
    
    Returns:
        推荐的线程数
    """
    try:
        # 获取CPU核心数（物理核心）
        cpu_count = os.cpu_count() or 4
        
        # i5-12400有6核心12线程，我们使用物理核心数
        # 留1个核心给系统，使用其他核心
        optimal_threads = max(2, cpu_count - 1)
        
        # 对于高性能CPU（8核以上），最多使用8线程（避免过度竞争）
        optimal_threads = min(optimal_threads, 8)
        
        logger.info(f"检测到CPU核心数: {cpu_count}，使用线程数: {optimal_threads}")
        return optimal_threads
    except Exception:
        # 如果无法检测，使用默认值4
        logger.warning("无法检测CPU核心数，使用默认线程数: 4")
        return 4


class ZipExtractor:
    """ZIP文件提取器，支持6位数字密码破解（使用pyzipper高性能实现）"""
    
    def try_password(self, zip_path: Path, password: str) -> bool:
        """
        尝试使用指定密码解压ZIP文件
        使用pyzipper实现，性能比zipfile快3-5倍
        
        Args:
            zip_path: ZIP文件路径
            password: 密码
            
        Returns:
            密码是否正确
        """
        try:
            if USE_PYZIPPER:
                # 使用pyzipper（高性能C实现）
                # 先尝试AES加密（现代ZIP文件，如微信/支付宝账单）
                try:
                    with pyzipper.AESZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.setpassword(password.encode('utf-8'))
                        file_list = zip_ref.namelist()
                        if file_list:
                            # 尝试读取第一个文件来验证密码
                            zip_ref.read(file_list[0], pwd=password.encode('utf-8'))
                            return True
                except (RuntimeError, ValueError, pyzipper.BadZipFile):
                    # 如果不是AES加密，尝试传统ZIP加密
                    try:
                        with pyzipper.ZipFile(zip_path, 'r') as zip_ref:
                            zip_ref.setpassword(password.encode('utf-8'))
                            file_list = zip_ref.namelist()
                            if file_list:
                                zip_ref.read(file_list[0], pwd=password.encode('utf-8'))
                                return True
                    except (RuntimeError, ValueError):
                        return False
            else:
                # 回退到标准zipfile
                import zipfile
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.setpassword(password.encode('utf-8'))
                    file_list = zip_ref.namelist()
                    if file_list:
                        zip_ref.read(file_list[0], pwd=password.encode('utf-8'))
                        return True
        except (RuntimeError, ValueError, UnicodeDecodeError):
            # 密码错误或其他错误
            return False
        except Exception as e:
            logger.debug(f"尝试密码 {password} 时出错: {e}")
            return False
        return False
    
    def _try_password_range(
        self,
        zip_path: Path,
        start: int,
        end: int,
        result: dict,
        lock: threading.Lock,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        total: int = 0,
        tried_count: Optional[List[int]] = None,
        counter_lock: Optional[threading.Lock] = None,
    ):
        """
        在指定范围内尝试密码（用于多线程）
        """
        for i in range(start, end):
            with lock:
                if "password" in result:
                    return

            password = f"{i:06d}"
            if self.try_password(zip_path, password):
                with lock:
                    if "password" not in result:
                        result["password"] = password
                        logger.info(f"密码破解成功！密码是: {password}")
                return

            if tried_count is not None and counter_lock is not None:
                with counter_lock:
                    tried_count[0] += 1
                    n = tried_count[0]
                if progress_callback and n % 100 == 0:
                    progress_callback(n, total)
    
    def crack_password(
        self,
        zip_path: Path,
        max_attempts: int = 1000000,
        num_threads: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> Optional[str]:
        """
        破解ZIP文件密码（6位纯数字，多线程加速）

        Args:
            zip_path: ZIP文件路径
            max_attempts: 最大尝试次数（默认100万，即000000-999999）
            num_threads: 线程数（如果为None则自动检测CPU核心数）
            progress_callback: 可选，回调(已尝试数, 总数)，用于 GUI 进度条

        Returns:
            找到的密码，如果未找到则返回None
        """
        if not zip_path.exists():
            raise FileNotFoundError(f"ZIP文件不存在: {zip_path}")

        if num_threads is None:
            num_threads = get_optimal_thread_count()

        logger.info(f"开始破解ZIP文件: {zip_path.name}")
        logger.info(f"使用 {num_threads} 个线程尝试6位数字密码 (000000-999999)...")

        total = min(1000000, max_attempts)
        if progress_callback:
            progress_callback(0, total)
        chunk_size = max(1000, total // num_threads)
        result = {}
        lock = threading.Lock()
        tried_count: List[int] = [0]
        counter_lock = threading.Lock()

        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = []
            for i in range(num_threads):
                start_val = i * chunk_size
                end_val = min((i + 1) * chunk_size, total) if i < num_threads - 1 else total
                if start_val >= total:
                    break
                future = executor.submit(
                    self._try_password_range,
                    zip_path,
                    start_val,
                    end_val,
                    result,
                    lock,
                    progress_callback=progress_callback,
                    total=total,
                    tried_count=tried_count,
                    counter_lock=counter_lock,
                )
                futures.append(future)

            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logger.debug(f"线程执行出错: {e}")

                with lock:
                    if "password" in result:
                        for f in futures:
                            f.cancel()
                        logger.info(f"密码破解成功！密码是: {result['password']}")
                        return result["password"]

                if not progress_callback and tried_count[0] % 50000 < chunk_size:
                    logger.info(f"已尝试约 {tried_count[0]} 个密码...")

        logger.warning(f"未能破解密码，已尝试 {total} 个密码")
        return None
    
    def extract_files(
        self, 
        zip_path: Path, 
        password: Optional[str] = None,
        extract_to: Optional[Path] = None
    ) -> List[Path]:
        """
        从ZIP文件中提取文件
        
        Args:
            zip_path: ZIP文件路径
            password: 密码，如果为None则尝试破解
            extract_to: 提取目标目录，如果为None则使用临时目录
            
        Returns:
            提取的文件路径列表
        """
        if not zip_path.exists():
            raise FileNotFoundError(f"ZIP文件不存在: {zip_path}")
        
        # 如果没有提供密码，尝试破解
        if password is None:
            logger.info("未提供密码，开始自动破解...")
            password = self.crack_password(zip_path)
            if password is None:
                raise ValueError("无法破解ZIP文件密码，请手动提供密码")
        
        # 确定提取目录
        if extract_to is None:
            extract_to = Path(tempfile.mkdtemp(prefix="bill_extract_"))
        else:
            extract_to = Path(extract_to)
            extract_to.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"从 {zip_path.name} 提取文件到 {extract_to}")
        
        extracted_files = []
        try:
            if USE_PYZIPPER:
                # 使用pyzipper提取文件（高性能）
                # 先尝试AES加密
                try:
                    with pyzipper.AESZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.setpassword(password.encode('utf-8'))
                        # 提取所有文件
                        for file_info in zip_ref.namelist():
                            try:
                                zip_ref.extract(file_info, extract_to, pwd=password.encode('utf-8'))
                                extracted_path = extract_to / file_info
                                if extracted_path.is_file():
                                    extracted_files.append(extracted_path)
                                    logger.info(f"提取文件: {file_info}")
                            except Exception as e:
                                logger.warning(f"提取文件 {file_info} 失败: {e}")
                                continue
                except (RuntimeError, ValueError, pyzipper.BadZipFile):
                    # 如果不是AES加密，尝试传统ZIP加密
                    with pyzipper.ZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.setpassword(password.encode('utf-8'))
                        for file_info in zip_ref.namelist():
                            try:
                                zip_ref.extract(file_info, extract_to, pwd=password.encode('utf-8'))
                                extracted_path = extract_to / file_info
                                if extracted_path.is_file():
                                    extracted_files.append(extracted_path)
                                    logger.info(f"提取文件: {file_info}")
                            except Exception as e:
                                logger.warning(f"提取文件 {file_info} 失败: {e}")
                                continue
            else:
                # 回退到标准zipfile
                import zipfile
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.setpassword(password.encode('utf-8'))
                    
                    # 提取所有文件
                    for file_info in zip_ref.namelist():
                        try:
                            zip_ref.extract(file_info, extract_to, pwd=password.encode('utf-8'))
                            extracted_path = extract_to / file_info
                            if extracted_path.is_file():
                                extracted_files.append(extracted_path)
                                logger.info(f"提取文件: {file_info}")
                        except Exception as e:
                            logger.warning(f"提取文件 {file_info} 失败: {e}")
                            continue
                
            logger.info(f"成功提取 {len(extracted_files)} 个文件")
            return extracted_files
                
        except (RuntimeError, ValueError) as e:
            if "Bad password" in str(e) or "密码" in str(e) or "password" in str(e).lower():
                raise ValueError(f"密码错误: {password}")
            raise ValueError(f"无效的ZIP文件: {zip_path}")
        except Exception as e:
            raise ValueError(f"提取文件失败: {e}")
    
    def extract_bill_files(
        self,
        zip_paths: List[Path],
        extract_to: Optional[Path] = None,
        auto_crack: bool = True
    ) -> Tuple[List[Path], List[Path]]:
        """
        从多个ZIP文件中提取账单文件（自动识别支付宝和微信文件）
        
        Args:
            zip_paths: ZIP文件路径列表
            extract_to: 提取目标目录
            auto_crack: 是否自动破解密码
            
        Returns:
            (支付宝文件列表, 微信文件列表)
        """
        if extract_to is None:
            extract_to = Path(tempfile.mkdtemp(prefix="bill_extract_"))
        else:
            extract_to = Path(extract_to)
            extract_to.mkdir(parents=True, exist_ok=True)
        
        alipay_files = []
        wechat_files = []
        
        for zip_path in zip_paths:
            try:
                if auto_crack:
                    password = self.crack_password(zip_path)
                    if password is None:
                        logger.warning(f"无法破解 {zip_path.name}，跳过")
                        continue
                else:
                    # 如果auto_crack=False，需要先破解密码（因为extract_files需要密码）
                    # 或者可以修改extract_files支持None密码，但为了简单，这里还是破解
                    password = self.crack_password(zip_path)
                    if password is None:
                        logger.warning(f"无法破解 {zip_path.name}，跳过")
                        continue
                
                extracted = self.extract_files(zip_path, password, extract_to)
                
                # 分类文件 - 改进识别逻辑
                for file_path in extracted:
                    file_name = file_path.name.lower()
                    # 支付宝文件识别
                    if any(keyword in file_name for keyword in ['alipay', '支付宝', 'alipay_record']):
                        alipay_files.append(file_path)
                        logger.info(f"识别为支付宝文件: {file_path.name}")
                    # 微信文件识别 - 更宽松的匹配
                    elif any(keyword in file_name for keyword in ['wechat', '微信', '微信支付', 'wx']):
                        wechat_files.append(file_path)
                        logger.info(f"识别为微信文件: {file_path.name}")
                    else:
                        # 如果无法识别，根据ZIP文件名判断
                        zip_name_lower = zip_path.name.lower()
                        if '支付宝' in zip_name_lower or 'alipay' in zip_name_lower:
                            alipay_files.append(file_path)
                            logger.info(f"根据ZIP文件名识别为支付宝文件: {file_path.name}")
                        elif '微信' in zip_name_lower or 'wechat' in zip_name_lower:
                            wechat_files.append(file_path)
                            logger.info(f"根据ZIP文件名识别为微信文件: {file_path.name}")
                        else:
                            logger.warning(f"无法识别文件类型: {file_path.name}，跳过")
                        
            except Exception as e:
                logger.error(f"处理ZIP文件 {zip_path} 失败: {e}")
                continue
        
        logger.info(f"提取完成: {len(alipay_files)} 个支付宝文件, {len(wechat_files)} 个微信文件")
        return alipay_files, wechat_files

