# LVS 09  |  EDA Studio  |  Python 3.9+
# check(actual, binding, target) -> sorted list of bad pin IDs
# Actual uses layout nets. Target is keyed by the paired layout pin.
# Compare names via binding. Missing pins or unknown names count as errors.
# Device pairs and types are pre-checked.
# Based on Yongfu Li, EDA Learning (CC BY 4.0), adapted by FanqinZeng
# https://github.com/yongfu-li/eda-learning

def check(actual, binding, target):
    bad = []
    for pin in sorted(actual.keys() | target.keys()):
        if pin not in actual or pin not in target:
            bad.append(pin)
            continue
        mapped = binding.get(actual[pin])
        if mapped != target[pin]:
            bad.append(pin)
    return bad

if __name__ == "__main__":
    tests = [
        ("Textbook", [{"X0.G":"net_a","X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], []),
        ("One wrong net", [{"X0.G":"net_y","X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X0.G"]),
        ("Missing pin", [{"X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X0.G"]),
        ("Extra pin", [{"X0.G":"net_a","X0.D":"net_y","X0.S":"net_vss","X0.B":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X0.B"]),
        ("Missing name", [{"X0.G":"net_a","X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X1.S"]),
        ("Valid alias", [{"X0.G":"net_a","X0.D":"w7","X0.S":"net_vss","X1.G":"net_a","X1.D":"w7","X1.S":"net_vdd"},{"net_a":"a","net_vss":"vss","net_vdd":"vdd","w7":"y"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], []),
        ("Rebound name", [{"X0.G":"net_a","X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"y","net_y":"a","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X0.D","X0.G","X1.D","X1.G"]),
        ("Two swapped", [{"X0.G":"net_y","X0.D":"net_a","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vdd"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X0.D","X0.G"]),
        ("Wrong X1 only", [{"X0.G":"net_a","X0.D":"net_y","X0.S":"net_vss","X1.G":"net_a","X1.D":"net_y","X1.S":"net_vss"},{"net_a":"a","net_y":"y","net_vss":"vss","net_vdd":"vdd"},{"X0.G":"a","X0.D":"y","X0.S":"vss","X1.G":"a","X1.D":"y","X1.S":"vdd"}], ["X1.S"]),
    ]
    passed = 0
    for title, args, want in tests:
        try:
            got = check(*args)
            ok = isinstance(got, list) and got == want
            passed += int(ok)
            print("PASS" if ok else "FAIL", title, "got", got, "expected", want)
        except Exception as error:
            print("ERROR", title, type(error).__name__, error)
    print(f"{passed}/{len(tests)}")
    if passed != len(tests):
        raise SystemExit(1)
