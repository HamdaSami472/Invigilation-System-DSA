class MinHeap:
    """Array-backed binary min-heap storing (key, item) pairs."""

    def __init__(self):
        self.entries = []

    def is_empty(self):
        return len(self.entries) == 0

    def size(self):
        return len(self.entries)

    def push(self, item, key):
        """Append a (key, item) pair and restore the heap property upwards."""
        self.entries.append((key, item))
        self._sift_up(len(self.entries) - 1)

    def pop_min(self):
        """Remove and return the (key, item) pair with the smallest key."""
        if self.is_empty():
            raise IndexError("pop_min from empty MinHeap")
        minimum_entry = self.entries[0]
        last_entry = self.entries.pop()
        if not self.is_empty():
            self.entries[0] = last_entry
            self._sift_down(0)
        return minimum_entry

    def _sift_up(self, index):
        while index > 0:
            parent_index = (index - 1) // 2
            if self.entries[index][0] < self.entries[parent_index][0]:
                temp_entry = self.entries[index]
                self.entries[index] = self.entries[parent_index]
                self.entries[parent_index] = temp_entry
                index = parent_index
            else:
                break

    def _sift_down(self, index):
        total_entries = len(self.entries)
        while True:
            left_index = 2 * index + 1
            right_index = 2 * index + 2
            smallest_index = index
            if left_index < total_entries and self.entries[left_index][0] < self.entries[smallest_index][0]:
                smallest_index = left_index
            if right_index < total_entries and self.entries[right_index][0] < self.entries[smallest_index][0]:
                smallest_index = right_index
            if smallest_index == index:
                break
            temp_entry = self.entries[index]
            self.entries[index] = self.entries[smallest_index]
            self.entries[smallest_index] = temp_entry
            index = smallest_index


class Queue:
    """FIFO queue backed by a list and a moving head index."""

    def __init__(self):
        self.items = []
        self.head = 0

    def is_empty(self):
        return self.head >= len(self.items)

    def enqueue(self, item):
        self.items.append(item)

    def dequeue(self):
        if self.is_empty():
            raise IndexError("dequeue from empty Queue")
        front_item = self.items[self.head]
        self.head = self.head + 1
        return front_item


class Stack:
    """LIFO stack wrapping a Python list."""

    def __init__(self):
        self.items = []

    def is_empty(self):
        return len(self.items) == 0

    def push(self, item):
        self.items.append(item)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty Stack")
        return self.items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty Stack")
        return self.items[len(self.items) - 1]


if __name__ == "__main__":
    demo_heap = MinHeap()
    demo_heap.push("teacher_b", (0.5, 2, "2"))
    demo_heap.push("teacher_a", (0.25, 1, "1"))
    first_out = demo_heap.pop_min()
    second_out = demo_heap.pop_min()

    demo_queue = Queue()
    demo_queue.enqueue("slot_1")
    demo_queue.enqueue("slot_2")
    queued_first = demo_queue.dequeue()

    demo_stack = Stack()
    demo_stack.push("action_1")
    demo_stack.push("action_2")
    top_item = demo_stack.peek()
    popped_item = demo_stack.pop()

    if first_out[1] == "teacher_a" and second_out[1] == "teacher_b" and queued_first == "slot_1" and top_item == "action_2" and popped_item == "action_2":
        print("structures ok")
