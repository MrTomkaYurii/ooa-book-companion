// Section 1.3. Parametric polymorphism in Java: bounded type parameter; type erasure.
import java.util.*;

interface Identifiable { String id(); }

record Courier(String id, String name) implements Identifiable {}
record Merchant(String id, String name) implements Identifiable {}

final class Repository<T extends Identifiable> {      // template with bound T
    private final Map<String, T> records = new LinkedHashMap<>();
    void save(T obj) { records.put(obj.id(), obj); }
    Optional<T> find(String id) { return Optional.ofNullable(records.get(id)); }
    int qty() { return records.size(); }
}

public class Repo {
    public static void main(String[] args) {
        var couriers = new Repository<Courier>();               // binding T := Courier
        couriers.save(new Courier("k-1", "Olena"));
        // couriers.save(new Merchant("p-1", "Varenychka"));  // compile error
        var merchants = new Repository<Merchant>();
        merchants.save(new Merchant("p-1", "Varenychka"));
        System.out.println(couriers.find("k-1").map(Courier::name).orElse("—"));
        System.out.println("A single class at run time: " + (couriers.getClass() == merchants.getClass()));
    }
}
