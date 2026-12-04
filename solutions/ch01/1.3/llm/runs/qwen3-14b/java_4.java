import java.math.BigDecimal;
import java.math.RoundingMode;

class Замовлення {
    private String номер;
    private СтатусЗамовлення статус;
    private java.util.List<Позиція> позиції;

    public Замовлення(String номер) {
        this.номер = номер;
        this.статус = СтатусЗамовлення.ЧЕРНЕТКА;
        this.позиції = new java.util.ArrayList<>();
    }

    public void додати(Позиція п) {
        if (статус == СтатусЗамовлення.ОФОРМЛЕНО) {
            throw new IllegalStateException("Неможливо додавати позиції до оформленого замовлення.");
        }
        позиції.add(п);
    }

    public void оформленити() {
        if (статус != СтатусЗамовлення.ЧЕРНЕТКА) {
            throw new IllegalStateException("Замовлення вже оформлено або оплачено.");
        }
        статус = СтатусЗамовлення.ОФОРМЛЕНО;
    }

    public Гроші сума() {
        BigDecimal total = BigDecimal.ZERO;
        for (Позиція п : позиції) {
            total = total.add(п.ціна().помножити(п.кількість()));
        }
        return new Гроші(total, "UAH");
    }

    public Гроші до_сплати(ПравилоЗнижки пр) {
        Гроші сума = сума();
        return сума.мінус(пр.знижка(сума));
    }

    public String toString() {
        return "Замовлення №" + номер + ", Статус: " + статус + ", Позиції: " + позиції.size();
    }
}

class Позиція {
    private String назва;
    private Гроші ціна;
    private Integer кількість;

    public Позиція(String назва, Гроші ціна, Integer кількість) {
        this.назва = назва;
        this.ціна = ціна;
        this.кількість = кількість;
    }

    public String назва() {
        return назва;
    }

    public Гроші ціна() {
        return ціна;
    }

    public Integer кількість() {
        return кількість;
    }

    public String toString() {
        return назва + " (" + ціна + " × " + кількість + ")";
    }
}

interface ПравилоЗнижки {
    Гроші знижка(Гроші сума);
}

class ЗнижкаВідСуми implements ПравилоЗнижки {
    private Гроші поріг;
    private Integer відсотки;

    public ЗнижкаВідСуми(Гроші поріг, Integer відсотки) {
        this.поріг = поріг;
        this.відсотки = відсотки;
    }

    @Override
    public Гроші знижка(Гроші сума) {
        if (сума.плюс(поріг).копійки() > поріг.копійки()) {
            return сума.частка(відсотки);
        } else {
            return new Гроші(BigDecimal.ZERO, "UAH");
        }
    }

    public String toString() {
        return "Знижка від суми: " + відсотки + "%, поріг: " + поріг;
    }
}

class БезЗнижки implements ПравилоЗнижки {
    @Override
    public Гроші знижка(Гроші сума) {
        return new Гроші(BigDecimal.ZERO, "UAH");
    }

    public String toString() {
        return "Без знижки";
    }
}

class Гроші {
    private final Integer копійки;
    private final String валюта;

    public Гроші(BigDecimal value, String валюта) {
        this.валюта = валюта;
        this.копійки = value.multiply(new BigDecimal(100)).setScale(0, RoundingMode.HALF_UP).intValue();
    }

    public Гроші(Integer копійки, String валюта) {
        this.валюта = валюта;
        this.копійки = копійки;
    }

    public static Гроші of(Integer копійки, String валюта) {
        return new Гроші(копійки, валюта);
    }

    public static Гроші of(BigDecimal value, String валюта) {
        return new Гроші(value.multiply(new BigDecimal(100)).setScale(0, RoundingMode.HALF_UP).intValue(), валюта);
    }

    public static Гроші parse(String str) {
        String[] parts = str.split("\\s+");
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid format");
        }
        BigDecimal value = new BigDecimal(parts[0]);
        String валюта = parts[1];
        return of(value, валюта);
    }

    public Гроші плюс(Гроші інші) {
        if (!валюта.equals(інші.валюта)) {
            throw new IllegalArgumentException("Гроші в різних валютах: " + валюта + " vs " + інші.валюта);
        }
        return new Гроші(копійки + інші.копійки, валюта);
    }

    public Гроші мінус(Гроші інші) {
        if (!валюта.equals(інші.валюта)) {
            throw new IllegalArgumentException("Гроші в різних валютах: " + валюта + " vs " + інші.валюта);
        }
        return new Гроші(копійки - інші.копійки, валюта);
    }

    public Гроші помножити(Integer n) {
        return new Гроші(копійки * n, валюта);
    }

    public Гроші частка(Integer відсотки) {
        BigDecimal value = new BigDecimal(копійки).divide(new BigDecimal(100)).multiply(new BigDecimal(відсотки));
        return new Гроші(value.setScale(0, RoundingMode.HALF_UP).intValue(), валюта);
    }

    public String toString() {
        BigDecimal value = new BigDecimal(копійки).divide(new BigDecimal(100));
        return value.stripTrailingZeros().toPlainString() + " " + валюта;
    }

    public boolean equals(Гроші other) {
        return валюта.equals(other.валюта) && копійки == other.копійки;
    }
}

enum СтатусЗамовлення {
    ЧЕРНЕТКА,
    ОФОРМЛЕНО,
    ОПЛАЧЕНО
}

abstract class Оплата {
    public abstract String опис();
    public abstract boolean можна_повернути();
}

class Картка extends Оплата {
    private final String маска;

    public Картка(String маска) {
        this.маска = маска;
    }

    @Override
    public String опис() {
        return "Оплата карткою: " + маска;
    }

    @Override
    public boolean можна_повернути() {
        return true;
    }
}

class Готівка extends Оплата {
    @Override
    public String опис() {
        return "Оплата готівкою";
    }

    @Override
    public boolean можна_повернути() {
        return false;
    }
}

class Бонуси extends Оплата {
    private final Integer кількість;

    public Бонуси(Integer кількість) {
        this.кількість = кількість;
    }

    @Override
    public String опис() {
        return "Оплата бонусами: " + кількість + " бонусів";
    }

    @Override
    public boolean можна_повернути() {
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        // Створення замовлення
        Замовлення замовлення = new Замовлення("1024");

        // Додавання позицій
        Гроші цінаБорщу = new Гроші(new BigDecimal("150.00"), "UAH");
        Гроші цінаПампушок = new Гроші(new BigDecimal("85.00"), "UAH");

        Позиція борщ = new Позиція("Борщ", цінаБорщу, 2);
        Позиція пампушки = new Позиція("Пампушки", цінаПампушок, 1);

        замовлення.додати(борщ);
        замовлення.додати(пампушки);

        // Оформлення замовлення
        замовлення.оформити();

        // Вивести суму замовлення
        System.out.println("Сума замовлення: " + замовлення.сума());

        // Знижка 10% від 300.00
        ПравилоЗнижки знижка10 = new ЗнижкаВідСуми(new Гроші(new BigDecimal("300.00"), "UAH"), 10);
        System.out.println("Сума до сплати зі знижкою: " + замовлення.до_сплати(знижка10));

        // Без знижки
        ПравилоЗнижки безЗнижки = new БезЗнижки();
        System.out.println("Сума до сплати без знижки: " + замовлення.до_сплати(безЗнижки));

        // Спроба додати позицію після оформлення
        try {
            замовлення.додати(new Позиція("Салат", new Гроші(new BigDecimal("100.00"), "UAH"), 1));
        } catch (IllegalStateException e) {
            System.out.println("Помилка: " + e.getMessage());
        }

        // Опис і можливість повернення для різних способів оплати
        Оплата картка = new Картка("**** 4242");
        System.out.println("Опис картки: " + картка.опис());
        System.out.println("Можна повернути картку? " + картка.можна_повернути());

        Оплата готівка = new Готівка();
        System.out.println("Опис готівки: " + готівка.опис());
        System.out.println("Можна повернути готівку? " + готівка.можна_повернути());

        Оплата бонуси = new Бонуси(500);
        System.out.println("Опис бонусів: " + бонуси.опис());
        System.out.println("Можна повернути бонуси? " + бонуси.можна_повернути());

        // Перевірка рівності Гроші
        Гроші гроші1 = new Гроші(new BigDecimal("100.00"), "UAH");
        Гроші гроші2 = new Гроші(new BigDecimal("100.00"), "UAH");
        System.out.println("Гроші(100) == Гроші(100)? " + гроші1.equals(гроші2));
    }
}
