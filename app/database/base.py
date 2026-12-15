from abc import ABC, abstractmethod
from contextlib import AbstractContextManager


class DatabaseBackend(ABC):
    @abstractmethod
    def init_db(self):
        pass

    @abstractmethod
    def connection(self) -> AbstractContextManager:
        pass

    @abstractmethod
    def is_duplicate(self, claim):
        pass

    @abstractmethod
    def meal_total(self, employee_id, expense_date, amount):
        pass

    @abstractmethod
    def save_claim_and_decision(self, claim, result):
        pass

    @abstractmethod
    def next_claim_id(self):
        pass

    @abstractmethod
    def list_claims(self, limit=100):
        pass

    @abstractmethod
    def stats(self):
        pass

    @abstractmethod
    def query_plans(self):
        pass

    @abstractmethod
    def add_indexes(self):
        pass
