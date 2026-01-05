# memory_monitor.py
# 메모리 사용량을 모니터링하는 유틸리티

import psutil
import os
import gc
from typing import Optional

class MemoryMonitor:
    """메모리 사용량 모니터링 클래스"""
    
    def __init__(self):
        self.process = psutil.Process(os.getpid())
        self.initial_memory = self.get_memory_mb()
        
    def get_memory_mb(self) -> float:
        """현재 메모리 사용량(MB) 반환"""
        return self.process.memory_info().rss / 1024 / 1024
    
    def get_memory_percent(self) -> float:
        """시스템 메모리 사용률(%) 반환"""
        return self.process.memory_percent()
    
    def print_status(self, label: Optional[str] = None):
        """현재 메모리 상태 출력"""
        current_mb = self.get_memory_mb()
        delta_mb = current_mb - self.initial_memory
        percent = self.get_memory_percent()
        
        prefix = f"[{label}] " if label else ""
        print(f"{prefix}메모리: {current_mb:.1f}MB "
              f"(+{delta_mb:.1f}MB, {percent:.1f}%)")
    
    def force_cleanup(self, label: Optional[str] = None):
        """강제 메모리 정리"""
        before = self.get_memory_mb()
        gc.collect()
        after = self.get_memory_mb()
        freed = before - after
        
        prefix = f"[{label}] " if label else ""
        print(f"{prefix}메모리 정리: {freed:.1f}MB 해제 "
              f"({before:.1f}MB → {after:.1f}MB)")

# 사용 예시
if __name__ == "__main__":
    monitor = MemoryMonitor()
    monitor.print_status("초기")
    
    # 메모리 사용
    data = [i for i in range(10000000)]
    monitor.print_status("데이터 로드 후")
    
    # 메모리 정리
    del data
    monitor.force_cleanup("정리 후")
