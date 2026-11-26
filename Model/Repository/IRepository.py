from abc import ABC, abstractmethod

class IRepository(ABC):
    @abstractmethod
    def add_item(self, key, value): pass
    @abstractmethod
    def get_item(self, key): pass
    @abstractmethod
    def remove_item(self, key): pass
    @abstractmethod
    def list_items(self): pass
    @abstractmethod
    def update_item(self, key, value): pass