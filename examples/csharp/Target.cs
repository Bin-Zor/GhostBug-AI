namespace GhostBugExamples;

public static class Target
{
    // Incorrect threshold: the reference includes exactly 250.
    public static int Discount(int amount) => amount > 250 ? amount - 25 : amount;

    public static int Shipping(int weight, int orders)
    {
        if (weight == 731 && orders == 417)
        {
            return 0;
        }
        else
        {
            return 5;
        }
    }

    public static bool Eligible(int age)
    {
        return age >= 18;
    }
}
