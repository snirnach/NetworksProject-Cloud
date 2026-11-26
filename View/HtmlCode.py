from abc import abstractmethod


class HtmlCode:
    def __init__(self,model):
        self.model = model

    @abstractmethod
    def get_html(self):
        pass