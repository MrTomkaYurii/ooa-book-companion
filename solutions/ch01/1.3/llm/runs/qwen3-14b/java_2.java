import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

// dataType: Гроші
class Гроші {
    private final int копійки;
    private final String валюта = "UAH";

    public Гроші(int копійки) {
        if (копійки < 0) {
            throw new IllegalArgumentException("Копійки не можуть бути від'ємними");
        }
        this.копійки = копійки;
    }

    public static Гроші of(double value) {
        BigDecimal bd = BigDecimal.valueOf(value);
        int cents = bd.multiply(BigDecimal.valueOf(100)).intValueExact();
        return new Гроші(cents);
    }

    public Гроші плюс(Гроші інші) {
        return new Гроші(копійки + інші.копійки);
    }

    public Гроші мінус(Гроші інші) {
        if (копійки < інші.копійки) {
            throw new IllegalArgumentException("Неможливо відняти більшу суму від меншої");
        }
        return new Гроші(копійки - інші.копійки);
    }

    public Гроші помножити(int n) {
        return new Гроші(копійки * n);
    }

    public Гроші частка(int відсотки) {
        if (відсотки < 0 || відсотки > 100) {
            throw new IllegalArgumentException("Відсотки мають бути в межах 0-100");
        }
        return new Гроші(копійки * відсотки / 100);
    }

    public String toString() {
        int гривні = копійки / 100;
        int копійки_ = копійки % 100;
        return String.format("%d.%02d %s", гривні, копійки_, валюта);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (obj == null || getClass() != obj.getClass()) return false;
        Гроші гроші = (Гроші) obj;
        return копійки == гроші.копійки;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(копійки);
    }
}

// enum СтатусЗамовлення
enum СтатусЗамовлення {
    ЧЕРНЕТКА, ОФОРМЛЕНО, ОПЛАЧЕНО
}

// interface ПравилоЗнижки
interface ПравилоЗнижки {
    Гроші знижка(Гроші сума);
}

// class ЗнижкаВідСуми
class ЗнижкаВідСуми implements ПравилоЗнижки {
    private final Гроші поріг;
    private final int відсотки;

    public ЗнижкаВідСуми(Гроші поріг, int відсотки) {
        this.поріг = поріг;
        this.відсотки = відсотки;
    }

    @Override
    public Гроші знижка(Гроші сума) {
        if (сума.копійки >= поріг.копійки) {
            return сума.частка(відсотки);
        } else {
            return Гроші.of(0);
        }
    }
}

// class БезЗнижки
class БезЗнижки implements ПравилоЗнижки {
    @Override
    public Гроші знижка(Гроші сума) {
        return Гроші.of(0);
    }
}

// dataType: Позиція
class Позиція {
    private final String назва;
    private final Гроші ціна;
    private final int кількість;

    public Позиція(String назва, Гроші ціна, int кількість) {
        this.назва = назва;
        this.ціна = ціна;
        this.кількість = кількість;
    }

    public String toString() {
        return назва + " " + ціна.toString() + " × " + кількість;
    }

    public Гроші сума() {
        return ціна.помножити(кількість);
    }
}

// abstract class Оплата
abstract class Оплата {
    public abstract String опис();
    public abstract boolean можна_повернути();
}

// class Картка
class Картка extends Оплата {
    private final String маска;

    public Картка(String маска) {
        this.маска = маска;
    }

    @Override
    public String опис() {
        return "Оплата карткою: ****" + маска;
    }

    @Override
    public boolean можна_повернути() {
        return true;
    }
}

// class Готівка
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

// class Бонуси
class Бонуси extends Оплата {
    private final int кількість;

    public Бонуси(int кількість) {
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

// class Замовлення
class Замовлення {
    private final String номер;
    private final СтатусЗамовлення статус;
    private final List<Позиція> позиції = new ArrayList<>();
    private ПравилоЗнижки правило;

    public Замовлення(String номер) {
        this.номер = номер;
        this.статус = СтатусЗамовлення.ЧЕРНЕТКА;
    }

    public void додати(Позиція п) {
        if (статус == СтатусЗамовлення.ОФОРМЛЕНО) {
            throw new IllegalStateException("Неможливо додати позицію після оформлення замовлення");
        }
        позиції.add(п);
    }

    public void оформити() {
        if (статус != СтатусЗамовлення.ЧЕРНЕТКА) {
            throw new IllegalStateException("Замовлення вже оформлено або оплачено");
        }
        this.статус = СтатусЗамовлення.ОФОРМЛЕНО;
    }

    public Гроші сума() {
        Гроші total = Гроші.of(0);
        for (Позиція п : позиції) {
            total = total.плюс(п.сума());
        }
        return total;
    }

    public Гроші до_сплати(ПравилоЗнижки пр) {
        this.правило = пр;
        Гроші сума = сума();
        Гроші знижка = пр.знижка(сума);
        return сума.мінус(знижка);
    }

    public String toString() {
        return "Замовлення №" + номер + ", статус: " + статус + ", позиції: " + позиції;
    }
}

// Функція для опису оплати
public class Main {
    public static void опис(Оплата оплата) {
        if (oplata instanceof Картка) {
            System.out.println("Це оплата карткою: " + ((Картка) оплата).маска);
        } else if (oplata instanceof Готівка) {
            System.out.println("Це оплата готівкою");
        } else if (oplata instanceof Бонуси) {
            System.out.println("Це оплата бонусами: " + ((Бонуси) оплата).кількість + " бонусів");
        } else {
            System.out.println("Невідомий тип оплати");
        }
    }

    public static void можна_повернути(Оплата оплата) {
        System.out.println("Можна повернути: " + оплата.можна_повернути());
    }

    public static void main(String[] args) {
        // Створення замовлення
        Замовлення замовлення = new Замовлення("1024");

        // Додавання позицій
        замовлення.додати(new Позиція("Борщ", Гроші.of(150.00), 2));
        замовлення.додати(new Позиція("Пампушки", Гроші.of(85.00), 1));

        // Оформлення замовлення
        замовлення.оформити();

        // Виведення суми
        System.out.println("Сума замовлення: " + замовлення.сума());

        // Знижка 10% від 300.00
        ПравилоЗнижки знижка10 = new ЗнижкаВідСуми(Гроші.of(300.00), 10);
        Гроші до_сплати_з_знижкою = замовлення.до_сплати(знижка10);
        System.out.println("До сплати зі знижкою: " + до_сплати_з_знижкою);

        // Без знижки
        ПравилоЗнижки безЗнижки = new БезЗнижки();
        Гроші до_сплати_без_знижки = замовлення.до_сплати(безЗнижки);
        System.out.println("До сплати без знижки: " + до_сплати_без_знижки);

        // Спроба додати позицію після оформлення
        try {
            замовлення.додати(new Позиція("Кава", Гроші.of(50.00), 1));
        } catch (IllegalStateException e) {
            System.out.println("Помилка: " + e.getMessage());
        }

        // Опис і можливість повернення для картки
        Оплата картка = new Картка("4242");
        опис(картка);
        можна_повернути(картка);

        // Для готівки
        Оплата готівка = new Готівка();
        опис(готівка);
        можна_повернути(готівка);

        // Для 500 бонусів
        Оплата бонуси = new Бонуси(500);
        опис(бонуси);
        можна_повернути(бонуси);

        // Перевірка рівності Гроші
        System.out.println("Гроші(100) == Гроші(100): " + (Гроші.of(100).equals(Гроші.of(100))));
    }
}
