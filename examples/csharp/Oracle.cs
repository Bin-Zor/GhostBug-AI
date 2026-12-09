namespace GhostBugExamples;

public static class Oracle
{
    public static int Discount(int amount) => amount >= 250 ? amount - 25 : amount;
    public static int Shipping(int weight, int orders) => 5;
    public static bool Eligible(int age) => age >= 18;
}
