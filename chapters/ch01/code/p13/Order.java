// Підрозділ 1.3. Фрагмент кейсу мовою Java 21 (record, sealed interface, switch з шаблонами).
import java.util.ArrayList;
import java.util.List;

record Гроші(long копійки, String валюта) {             // тип даних: equals/hashCode за значенням
    static final Гроші НУЛЬ = new Гроші(0, "UAH");
    static Гроші грн(long копійки) { return new Гроші(копійки, "UAH"); }

    Гроші плюс(Гроші інші) {
        if (!інші.валюта.equals(валюта)) throw new IllegalArgumentException("різні валюти");
        return new Гроші(копійки + інші.копійки, валюта);
    }
    Гроші мінус(Гроші інші) { return плюс(new Гроші(-інші.копійки, інші.валюта)); }
    Гроші помножити(int n) { return new Гроші(копійки * n, валюта); }
    Гроші частка(int відсотки) { return new Гроші(копійки * відсотки / 100, валюта); }
    @Override public String toString() {
        return String.format("%d.%02d %s", копійки / 100, копійки % 100, валюта);
    }
}

enum СтатусЗамовлення { ЧЕРНЕТКА, ОФОРМЛЕНО, ОПЛАЧЕНО }

interface ПравилоЗнижки { Гроші знижка(Гроші сума); }     // відкрита ієрархія

record ЗнижкаВідСуми(Гроші поріг, int відсотки) implements ПравилоЗнижки {
    public Гроші знижка(Гроші сума) {
        return сума.копійки() >= поріг.копійки() ? сума.частка(відсотки) : Гроші.НУЛЬ;
    }
}

final class БезЗнижки implements ПравилоЗнижки {
    public Гроші знижка(Гроші сума) { return Гроші.НУЛЬ; }
}

sealed interface Оплата permits Картка, Готівка, Бонуси {}   // закрита ієрархія
record Картка(String маска) implements Оплата {}
record Готівка() implements Оплата {}
record Бонуси(int кількість) implements Оплата {}

record Позиція(String назва, Гроші ціна, int кількість) {}

final class Замовлення {
    private final String номер;
    private final List<Позиція> позиції = new ArrayList<>();
    private СтатусЗамовлення статус = СтатусЗамовлення.ЧЕРНЕТКА;

    Замовлення(String номер) { this.номер = номер; }

    void додати(Позиція п) {
        if (статус != СтатусЗамовлення.ЧЕРНЕТКА) throw new IllegalStateException("замовлення вже оформлено");
        позиції.add(п);
    }
    void оформити() {
        if (позиції.isEmpty()) throw new IllegalStateException("порожнє замовлення");
        статус = СтатусЗамовлення.ОФОРМЛЕНО;
    }
    Гроші сума() {
        Гроші с = Гроші.НУЛЬ;
        for (Позиція п : позиції) с = с.плюс(п.ціна().помножити(п.кількість()));
        return с;
    }
    Гроші доСплати(ПравилоЗнижки правило) {
        Гроші с = сума();
        return с.мінус(правило.знижка(с));
    }
}

public class Order {
    static String опис(Оплата оплата) {
        return switch (оплата) {                        // компілятор перевіряє повноту
            case Картка к -> "картка " + к.маска();
            case Готівка г -> "готівка курʼєру";
            case Бонуси б -> б.кількість() + " бонусів";
        };
    }
    static boolean можнаПовернути(Оплата оплата) { return !(оплата instanceof Готівка); }
    static String такНі(boolean b) { return b ? "так" : "ні"; }

    public static void main(String[] args) {
        var з = new Замовлення("1024");
        з.додати(new Позиція("Борщ", Гроші.грн(15000), 2));
        з.додати(new Позиція("Пампушки", Гроші.грн(8500), 1));
        з.оформити();
        System.out.println("Сума: " + з.сума());
        System.out.println("До сплати (знижка від суми): " + з.доСплати(new ЗнижкаВідСуми(Гроші.грн(30000), 10)));
        System.out.println("До сплати (без знижки): " + з.доСплати(new БезЗнижки()));
        try {
            з.додати(new Позиція("Узвар", Гроші.грн(4000), 1));
            System.out.println("Зміна після оформлення: дозволено");
        } catch (IllegalStateException e) {
            System.out.println("Зміна після оформлення: відхилено");
        }
        for (Оплата о : List.of(new Картка("**** 4242"), new Готівка(), new Бонуси(500)))
            System.out.println(опис(о) + " | повернення: " + такНі(можнаПовернути(о)));
        System.out.println("Гроші рівні за значенням: " + такНі(Гроші.грн(100).equals(Гроші.грн(100))));
    }
}
