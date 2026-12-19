from collections import defaultdict

from django.http import Http404


class Branches:
    """Keep every lookup inside the already authorized thread."""

    def __init__(self, thread):
        self.parents = {}
        self.children = defaultdict(list)
        if thread:
            for pk, parent in thread.turns.order_by("pk").values_list("pk", "previous"):
                self.parents[pk] = parent
                self.children[parent].append(pk)
        self.tip = thread.tip if thread and thread.tip in self.parents else next(reversed(self.parents), None)
        self.path = self.ancestors(self.tip)

    def ancestors(self, pk):
        path = []
        while pk in self.parents:
            path.append(pk)
            parent = self.parents[pk]
            if parent is None or parent >= pk:
                break
            pk = parent
        return path

    def parse(self, value):
        if not value.isascii() or not value.isdigit() or len(value) > 19 or int(value) not in self.parents:
            raise Http404
        return int(value)

    def select(self, value):
        pk = self.parse(value)
        while self.children[pk]:
            pk = self.children[pk][-1]
        return pk

    def versions(self, pk):
        return self.children[self.parents[pk]]
