using System.Text.Json;
using GhostBugExamples;

// Only compiled, checked-in demonstration methods run here; no untrusted source.
if (args.Length != 1) throw new ArgumentException("Supply the GhostBug report.");
using var doc = JsonDocument.Parse(File.ReadAllText(args[0]));
int verified = 0;
foreach (var method in doc.RootElement.GetProperty("methods").EnumerateArray())
{
    var counter = method.GetProperty("counterexample");
    if (counter.ValueKind == JsonValueKind.Null) continue;
    var inputs = counter.GetProperty("inputs");
    int Get(string key) => inputs.GetProperty(key).GetInt32();
    string name = method.GetProperty("name").GetString()!;
    (int actual, int expected) = name switch
    {
        "Discount" => (Target.Discount(Get("amount")), Oracle.Discount(Get("amount"))),
        "Shipping" => (Target.Shipping(Get("weight"), Get("orders")), Oracle.Shipping(Get("weight"), Get("orders"))),
        _ => throw new InvalidOperationException($"Unexpected counterexample: {name}")
    };
    if (actual == expected ||
        actual != counter.GetProperty("actual")[2].GetInt32() ||
        expected != counter.GetProperty("expected")[2].GetInt32())
        throw new Exception($"Counterexample did not reproduce in CLR: {name}");
    verified++;
    Console.WriteLine($"PASS: CLR reproduced {name}, actual={actual}, expected={expected}");
}
if (verified != 2) throw new Exception($"Expected two counterexamples, verified {verified}.");
