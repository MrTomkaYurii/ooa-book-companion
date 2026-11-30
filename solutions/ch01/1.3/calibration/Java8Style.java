// Синтетичний зразок для калібрування checklist_13.py (НЕ відповідь LLM): типові помилки М1, М3, М5, П1, М9.
import java.util.*;
class Гроші { public long копійки; public String валюта = "UAH"; Гроші(long к) { копійки = к; } }
abstract class Оплата {}
class Картка extends Оплата { String маска; }
class Готівка extends Оплата {}
class Бонуси extends Оплата { int кількість; }
class Замовлення {
    public String номер;
    private List<Object> позиції = new ArrayList<>();
    String опис(Оплата оплата) {
        switch (оплата) {
            case Картка к: return "картка";
            default: return "інше";
        }
    }
    void зберегти() { try { Thread.sleep(1); } catch (InterruptedException e) {} }
}
