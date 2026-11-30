workspace "Платформа доставки" "Завдання 2.4-4: рівні контексту системи й контейнерів C4 за рис. 2.15" {

    !identifiers flat

    model {
        client = person "Клієнт" "Оформлює й оплачує замовлення"
        seller = person "Продавець" "Приймає й готує замовлення"
        courier = person "Курʼєр" "Забирає й вручає замовлення"
        psp = softwareSystem "Платіжний провайдер" "Проводить платежі" "External"

        platform = softwareSystem "Платформа доставки" "Замовлення й доставка їжі" {
            customers = container "Клієнти" "Обмежений контекст"
            catalog = container "Каталог" "Обмежений контекст"
            orders = container "Замовлення" "Обмежений контекст"
            payments = container "Платежі" "Обмежений контекст"
            delivery = container "Доставка" "Обмежений контекст"
        }

        client -> customers "Оформлює замовлення"
        seller -> orders "Приймає замовлення"
        courier -> delivery "Оновлює стан доставки"
        payments -> psp "Проводить платіж"

        customers -> orders "ОформленняЗамовлення"
        orders -> catalog "ПошукТоварів"
        orders -> payments "Оплата"
        orders -> delivery "ПризначенняКурʼєра"
        # залежність підписника від видавця — у тому самому напрямку, що й на рис. 2.15
        orders -> payments "підписка: ЗамовленняОплачено" "" "Event"
        orders -> delivery "підписка: ДоставкуЗавершено" "" "Event"
    }

    views {
        systemContext platform "Context" {
            include *
            autolayout lr
        }
        container platform "Containers" {
            include *
            autolayout tb
        }
    }
}
