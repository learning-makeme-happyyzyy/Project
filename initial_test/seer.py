import random

def simulate():
    counts = [0]*32
    steps = 0
    while any(c == 0 for c in counts):
        pool = [i for i in range(32) if counts[i] < 4]
        counts[random.choice(pool)] += 1
        steps += 1
    return steps

N = 20000
total = 0
best = 0
for _ in range(N):
    v = simulate()
    total += v
    best = max(best, v)

print("平均抽取次数 =", total / N)
print("最多抽取次数（观察到）=", best)
print("平均天数 =", total / N / 12)
