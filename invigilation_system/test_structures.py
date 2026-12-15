from structures import MinHeap, Queue, Stack


def test_min_heap():
    """Verify MinHeap returns items in ascending key order when pushed out of order."""
    heap = MinHeap()
    entries = [
        ("t4", (0.75, 3, "4")),
        ("t1", (0.20, 1, "1")),
        ("t3", (0.50, 2, "3")),
        ("t2", (0.20, 1, "2")),
    ]
    for item, key in entries:
        heap.push(item, key)

    if heap.size() != 4 or heap.is_empty():
        print("FAIL: MinHeap size or is_empty check failed")
        return False

    popped_keys = []
    while not heap.is_empty():
        key, item = heap.pop_min()
        popped_keys.append(key)

    expected_keys = [
        (0.20, 1, "1"),
        (0.20, 1, "2"),
        (0.50, 2, "3"),
        (0.75, 3, "4"),
    ]
    if popped_keys == expected_keys:
        print("PASS: MinHeap pushed out of order returns ascending keys")
        return True
    print("FAIL: MinHeap order mismatch")
    return False


def test_queue():
    """Verify Queue returns items in FIFO order and raises IndexError when empty."""
    queue = Queue()
    items = ["slot_1", "slot_2", "slot_3"]
    for item in items:
        queue.enqueue(item)

    dequeued = []
    while not queue.is_empty():
        dequeued.append(queue.dequeue())

    empty_raised = False
    try:
        queue.dequeue()
    except IndexError:
        empty_raised = True

    if dequeued == items and empty_raised:
        print("PASS: Queue returns items in FIFO order")
        return True
    print("FAIL: Queue FIFO check failed")
    return False


def test_stack():
    """Verify Stack returns items in LIFO order and supports peek."""
    stack = Stack()
    items = ["step_1", "step_2", "step_3"]
    for item in items:
        stack.push(item)

    if stack.peek() != "step_3":
        print("FAIL: Stack peek did not return top item")
        return False

    popped = []
    while not stack.is_empty():
        popped.append(stack.pop())

    if popped == ["step_3", "step_2", "step_1"]:
        print("PASS: Stack returns items in LIFO order")
        return True
    print("FAIL: Stack LIFO check failed")
    return False


if __name__ == "__main__":
    heap_ok = test_min_heap()
    queue_ok = test_queue()
    stack_ok = test_stack()
    if heap_ok and queue_ok and stack_ok:
        print("all structure tests passed")
