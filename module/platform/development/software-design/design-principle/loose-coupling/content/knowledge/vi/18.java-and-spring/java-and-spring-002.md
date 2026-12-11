# Giới hạn truy cập bằng package và các mức truy cập Java

Một phần quan trọng của thiết kế liên kết lỏng là kiểm soát những gì một thành phần được phép nhìn thấy và sử dụng. Nếu mọi lớp, constructor, field và phương thức đều để public, các thành phần bên ngoài có thể phụ thuộc vào chi tiết triển khai. Khi đó, một thay đổi nội bộ dễ trở thành thay đổi hợp đồng, buộc nhiều caller phải sửa theo.

Java cung cấp các mức truy cập public, protected, package-private (không ghi modifier) và private. Kết hợp các mức này với cách tổ chức package giúp giới hạn bề mặt API, giữ các helper ở phạm vi nội bộ và công bố đúng những khả năng mà consumer cần. Package vì vậy không chỉ là nơi đặt tên lớp; nó còn là một ranh giới thiết kế để gom những thành phần có liên quan và kiểm soát cách chúng cộng tác.

Trong module loose coupling, hãy dùng package và access modifier để bảo vệ quyết định triển khai. Consumer nên phụ thuộc vào một API nhỏ, ổn định; các lớp hỗ trợ, trạng thái và thuật toán nội bộ nên có phạm vi truy cập hẹp nhất đáp ứng được nhu cầu.

## 1. Vì sao phạm vi truy cập ảnh hưởng đến liên kết?

Giả sử một ứng dụng quản lý đơn hàng có các lớp:

- OrderService điều phối ca sử dụng.
- OrderRules kiểm tra quy tắc nội bộ.
- OrderRepository lưu và đọc đơn hàng.
- OrderMapper chuyển đổi giữa domain object và entity của ORM.
- OrderController nhận request HTTP.

Nếu tất cả các lớp đều public, bất kỳ package nào cũng có thể gọi trực tiếp OrderRules, tạo OrderMapper hoặc truy cập các chi tiết mà nhóm phát triển chưa định hỗ trợ như hợp đồng. Theo thời gian, nhiều caller có thể phụ thuộc vào các lớp này. Khi muốn thay ORM, đổi thuật toán kiểm tra hoặc gom lại các bước xử lý, phạm vi thay đổi bị mở rộng.

Nếu chỉ công bố OrderService và các kiểu dữ liệu thực sự cần cho consumer, còn OrderRules và helper được giữ package-private, caller chỉ có thể sử dụng API đã chọn. Phần triển khai còn lại có thể được tái cấu trúc trong phạm vi package mà không làm các package khác phụ thuộc trực tiếp.

Một quy tắc hữu ích là: **mức truy cập càng rộng thì số caller có thể phụ thuộc càng lớn**. Chỉ mở rộng phạm vi khi có consumer thực sự cần và hợp đồng đã được thiết kế để hỗ trợ họ.

## 2. Package là ranh giới tổ chức và cộng tác

Package nhóm các kiểu có liên quan dưới một namespace. Ví dụ:

~~~text
com.acme.orders
  OrderService.java
  Order.java
  OrderRules.java
  OrderFactory.java

com.acme.orders.web
  OrderController.java

com.acme.orders.persistence
  JpaOrderRepository.java
  OrderMapper.java
~~~

Tên package giúp thể hiện trách nhiệm và tránh xung đột tên lớp. Tuy nhiên, có một quy tắc quan trọng: **package con không phải là cùng package với package cha**. com.acme.orders.web và com.acme.orders là hai package khác nhau. Thành phần package-private trong com.acme.orders không tự động truy cập được từ com.acme.orders.web.

Package nên được thiết kế theo nhóm trách nhiệm có ý nghĩa. Trong một module nghiệp vụ, có thể gom những lớp cộng tác chặt chẽ vào cùng package để chúng dùng các thành phần package-private. API công khai được đặt ở vị trí có chủ đích. Tránh tạo quá nhiều package nhỏ chỉ vì mỗi lớp có một folder riêng, hoặc gom toàn bộ ứng dụng vào một package lớn khiến ranh giới không rõ.

### Package theo tính năng và package theo tầng

Một cấu trúc theo tầng có thể trông như sau:

~~~text
com.acme.controller
com.acme.service
com.acme.repository
com.acme.mapper
~~~

Khi đó, một thay đổi trong tính năng đơn hàng có thể chạm tới nhiều package chung; các lớp thuộc tính năng khác cũng có thể truy cập rộng vào implementation của nhau.

Một cấu trúc theo tính năng có thể rõ hơn:

~~~text
com.acme.orders
  OrderService.java
  Order.java
  OrderRules.java
  OrderRepository.java

com.acme.payments
  PaymentService.java
  Payment.java
  PaymentRules.java
  PaymentRepository.java
~~~

Mỗi package có thể giữ các cộng tác viên nội bộ ở phạm vi package-private và công bố một API nhỏ cho tính năng khác. Cách tổ chức cụ thể tùy kiến trúc; điều quan trọng là package phản ánh ranh giới thay đổi và quyền sở hữu trách nhiệm.

## 3. Bốn mức truy cập của Java

Java có bốn mức truy cập cho thành viên lớp và constructor:

| Modifier | Cùng class | Cùng package | Subclass ở package khác | Lớp không liên quan ở package khác |
| --- | --- | --- | --- | --- |
| private | Có | Không trực tiếp | Không trực tiếp | Không |
| package-private (không ghi modifier) | Có | Có | Không nếu khác package | Không |
| protected | Có | Có | Có, theo quy tắc truy cập protected | Không |
| public | Có | Có | Có | Có, nếu package/module cho phép truy cập |

Bảng này mô tả quyền truy cập ở cấp ngôn ngữ Java. Với ứng dụng dùng Java Platform Module System (JPMS), package còn phải được module xuất theo quy tắc tương ứng để module khác truy cập được kiểu public.

### private: chỉ mở bên trong kiểu sở hữu

private giới hạn field, constructor, method hoặc nested type ở phạm vi lớp khai báo theo quy tắc truy cập private của Java. Nested class và lớp bao ngoài có thể truy cập các thành viên private của nhau trong cùng cấu trúc lớp theo quy tắc ngôn ngữ.

Dùng private cho trạng thái và chi tiết không phải hợp đồng của lớp:

~~~java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    private void ensureCanShip() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Order is not paid");
        }
    }
}

final class OrderRules {
    static void validateLines(List<OrderLine> lines) {
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}
~~~

Caller có thể hỏi trạng thái qua phương thức công khai, nhưng không thể trực tiếp gán status hoặc gọi ensureCanShip(). Lớp kiểm soát cách trạng thái thay đổi và có thể bổ sung bất biến mà không để caller tùy ý phá vỡ.

### Package-private: cộng tác nội bộ trong cùng package

Nếu không ghi modifier, thành viên có phạm vi package-private. Đây là mức truy cập mặc định trong Java:

~~~java
package com.acme.orders;

final class OrderRules {
    static void validateCanPlace(PlaceOrderCommand command) {
        if (command.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}
~~~

OrderRules chỉ được dùng từ các kiểu trong package com.acme.orders. Một OrderService cùng package có thể gọi nó:

~~~java
package com.acme.orders;

public final class OrderService {
    public OrderResult place(PlaceOrderCommand command) {
        OrderRules.validateCanPlace(command);
        // Điều phối phần còn lại của use case
        return OrderResult.accepted();
    }
}
~~~

Một controller ở com.acme.orders.web không thể gọi trực tiếp OrderRules. Nó gọi API OrderService. Như vậy, package-private tạo một ranh giới cộng tác bên trong package mà không buộc phải công bố helper thành API cho toàn ứng dụng.

Package-private đặc biệt hữu ích cho implementation class, factory nội bộ, validator, helper và kiểu dữ liệu chỉ được dùng trong một nhóm lớp cộng tác.

### protected: dành cho cùng package và lớp con

protected cho phép truy cập từ cùng package. Ngoài package, nó cho phép lớp con truy cập thành viên được bảo vệ thông qua các quy tắc kế thừa của Java.

Ví dụ lớp cha:

~~~java
package com.acme.library;

public class BaseParser {
    protected void beforeParse() {
        // Hook mở rộng cho subclass
    }
}
~~~

Lớp con ở package khác có thể gọi hook được bảo vệ của chính nó:

~~~java
package com.acme.application;

import com.acme.library.BaseParser;

public final class CsvParser extends BaseParser {
    public void parse() {
        beforeParse();
        // Phân tích nội dung CSV
    }
}
~~~

Quy tắc protected ngoài package có giới hạn quan trọng: trong code của subclass, việc truy cập qua một tham chiếu phải phù hợp với kiểu của subclass hoặc subtype của nó. Không thể coi protected như public chỉ vì caller nằm trong một lớp con. Ví dụ, một subclass ở package khác không được tùy ý truy cập thành viên protected của một đối tượng BaseParser bất kỳ thông qua biến có kiểu BaseParser.

~~~java
package com.acme.application;

import com.acme.library.BaseParser;

public final class CsvParser extends BaseParser {
    void inspect(CsvParser other, BaseParser base) {
        other.beforeParse(); // Được phép: tham chiếu có kiểu CsvParser
        // base.beforeParse(); // Không được phép ở package khác
    }
}
~~~

Chỉ dùng protected khi thiết kế một điểm mở rộng cho subclass và có hợp đồng rõ về cách override. Nếu không chủ đích hỗ trợ kế thừa, lớp có thể là final, phương thức có thể là private hoặc package-private. protected quá rộng dễ khiến lớp cha bị ràng buộc với các subclass bên ngoài và làm thay đổi nội bộ trở nên khó khăn.

### public: API có thể được caller bên ngoài sử dụng

public mở thành viên hoặc kiểu cho các caller có quyền truy cập theo package và module:

~~~java
package com.acme.orders;

public final class OrderService {
    public OrderResult place(PlaceOrderCommand command) {
        // Ca sử dụng công khai
        return OrderResult.accepted();
    }
}
~~~

OrderService là một phần API mà package khác có thể sử dụng. Hãy giữ public method tập trung vào hành vi có ý nghĩa, kiểu tham số ổn định và kết quả rõ ràng. Tránh công khai field hoặc các phương thức chỉ phục vụ một bước triển khai nội bộ.

## 4. Mức truy cập của top-level type

Một lớp hoặc interface cấp cao nhất (top-level) trong Java chỉ có thể là public hoặc package-private. Không thể khai báo top-level class là private hoặc protected.

~~~java
package com.acme.orders;

public final class OrderService {
    // Có thể được truy cập từ package khác nếu module cho phép.
}

final class OrderRules {
    // Chỉ dùng trong package com.acme.orders.
}
~~~

Thông thường, mỗi file .java có tối đa một top-level type public và tên file trùng tên type công khai đó. Các top-level type package-private khác có thể ở cùng file nếu cách tổ chức dễ đọc, nhưng nên cân nhắc tách file để quản lý và tìm kiếm thuận tiện.

Một nested class, nested interface, nested enum hoặc nested record được khai báo bên trong kiểu khác có thể dùng các mức truy cập phù hợp như private, protected, package-private hoặc public. Nếu nested type chỉ là chi tiết nội bộ, thường nên để private static khi không cần giữ tham chiếu tới instance bên ngoài.

## 5. Constructor cũng là một phần của API

Mức truy cập của constructor quyết định ai có thể tạo instance. Một lớp có public nhưng constructor package-private có thể chỉ được khởi tạo từ package của nó hoặc qua factory công khai.

Ví dụ, giới hạn việc tạo Order để buộc mọi đơn hàng đi qua factory:

~~~java
package com.acme.orders;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;

    Order(OrderId id, List<OrderLine> lines) {
        this.id = id;
        this.lines = List.copyOf(lines);
    }

    public static Order create(OrderId id, List<OrderLine> lines) {
        OrderRules.validateLines(lines);
        return new Order(id, lines);
    }
}
~~~

Constructor không công khai nên caller ngoài package không thể tạo một Order tùy ý bằng new. Họ phải gọi Order.create, nơi có thể kiểm tra dữ liệu và bảo vệ bất biến. Nếu factory cần được gọi từ package khác, factory method được công bố public.

Các constructor có thể là private để áp dụng factory, singleton hoặc utility class. Với lớp abstract, constructor protected hoặc package-private có thể giới hạn phạm vi subclass hoặc nơi tạo lớp con. Hãy chọn theo hợp đồng khởi tạo, không chỉ theo thói quen.

## 6. Thiết kế API nhỏ và giữ implementation ở phạm vi nội bộ

Một package có thể công bố một facade công khai, trong khi giữ các bước thực thi package-private:

~~~java
package com.acme.orders;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderResult place(PlaceOrderCommand command) {
        OrderRules.validateCanPlace(command);
        Order order = OrderFactory.create(command);
        repository.save(order);
        return OrderResult.from(order);
    }
}

final class OrderRules {
    static void validateCanPlace(PlaceOrderCommand command) {
        if (command.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}

final class OrderFactory {
    static Order create(PlaceOrderCommand command) {
        return Order.from(command);
    }
}
~~~

Các lớp bên ngoài chỉ thấy OrderService và kiểu dữ liệu được công bố. OrderRules và OrderFactory có thể thay đổi hoặc được hợp nhất mà không buộc caller ngoài package thay đổi.

Đây là một dạng encapsulation ở cấp package. Nó làm giảm số điểm mà các package khác có thể phụ thuộc và giúp package sở hữu các quyết định nội bộ.

### Không nhầm package-private với package con

Nếu chuyển OrderRules sang com.acme.orders.internal, nó không còn package-private accessible từ com.acme.orders. Hai package khác nhau dù tên có tiền tố chung. Khi tách package, cần chọn một trong các hướng:

- Đặt helper cùng package với các lớp cần cộng tác.
- Công bố một interface/API nhỏ nếu thực sự cần giao tiếp qua package.
- Dùng module boundary để không export package nội bộ ra ngoài module.

Không nên đổi mọi helper thành public chỉ để giải quyết một vấn đề tổ chức package.

## 7. Giới hạn truy cập và Java Platform Module System

Trong dự án dùng Java Platform Module System (JPMS), module descriptor module-info.java bổ sung một lớp kiểm soát ở cấp module. Một kiểu public trong package không được export sẽ không tự động trở thành API mà module khác có thể dùng.

Ví dụ:

~~~java
module com.acme.orders {
    exports com.acme.orders;
}
~~~

Module chỉ xuất package com.acme.orders cho module khác. Package implementation không được export có thể giữ các kiểu public phục vụ cộng tác nội bộ trong module nhưng không mở API đó cho module bên ngoài theo cách truy cập thông thường.

Hai chỉ thị thường gặp:

- exports: công bố public types trong package cho module khác sử dụng.
- opens: cho phép truy cập phản chiếu (reflection) sâu vào package theo phạm vi đã khai báo; thường cần cho framework serialization, dependency injection hoặc ORM.

opens không thay thế exports. Một package được mở cho reflection không có nghĩa mọi module có thể import và gọi public API của package đó theo cách thông thường.

Ví dụ:

~~~java
module com.acme.orders {
    exports com.acme.orders;
    opens com.acme.orders.persistence to org.hibernate.orm.core;
}
~~~

Trong ví dụ, API được xuất cho consumer; package persistence chỉ mở cho module ORM đã chỉ định để phục vụ reflection. Đây là một cách giảm bề mặt truy cập ở cấp module.

Không phải dự án Java nào cũng dùng JPMS. Nếu ứng dụng chạy trên classpath hoặc chưa có module-info.java, access modifier và package vẫn có tác dụng ở cấp ngôn ngữ, nhưng không có lớp đóng gói module như ví dụ trên.

## 8. public không đồng nghĩa với API ổn định

Một thành viên public có thể bị nhiều caller sử dụng, nhưng không có nghĩa nó nên trở thành hợp đồng được hỗ trợ lâu dài. Nếu public một kiểu chỉ để thuận tiện cho một test hoặc một lớp nội bộ ở package khác, API bị mở rộng mà không có lý do kiến trúc.

Trước khi công bố một type hoặc method, hãy hỏi:

- Có consumer nào thực sự cần truy cập từ package khác không?
- Đây có phải hành vi mà module muốn hỗ trợ không?
- Kiểu tham số và kiểu trả về có làm lộ framework hoặc entity nội bộ không?
- Có thể giữ implementation package-private và cung cấp facade nhỏ hơn không?
- Nếu thay đổi chữ ký trong tương lai, có bao nhiêu caller bị ảnh hưởng?

Public API nên phản ánh nhu cầu của consumer, không phản ánh cấu trúc lớp bên trong. Nếu một lớp public chỉ vì framework cần tạo nó, hãy cân nhắc cách đăng ký bean, factory hoặc adapter phù hợp trước khi mở rộng API nghiệp vụ.

## 9. Kết hợp package với Dependency Inversion và Dependency Injection

Access modifier giúp giới hạn ai có thể gọi một thành phần; Dependency Inversion giúp xác định thành phần nào phụ thuộc vào hợp đồng nào; Dependency Injection giúp cung cấp implementation tại ranh giới khởi tạo. Ba cơ chế này bổ trợ nhau.

Ví dụ, package nghiệp vụ công bố một port:

~~~java
package com.acme.orders;

public interface OrderRepository {
    void save(Order order);
}
~~~

Implementation database nằm trong package hạ tầng:

~~~java
package com.acme.orders.persistence;

public final class JpaOrderRepository implements OrderRepository {
    // Dùng ORM để lưu dữ liệu.
}
~~~

Application service phụ thuộc vào port:

~~~java
package com.acme.orders;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

Composition root tạo JpaOrderRepository và truyền vào OrderService. Nếu module sử dụng JPMS, module có thể export package chứa port nhưng không export package persistence. Như vậy, consumer có thể dùng hợp đồng, trong khi implementation vẫn được giữ bên trong module.

Lưu ý: ví dụ trên dùng OrderRepository là public vì adapter ở package khác cần implement và composition root cần tham chiếu. Nếu muốn giữ interface package-private, adapter phải ở cùng package hoặc kiến trúc module phải được tổ chức lại sao cho hợp đồng vẫn được truy cập hợp lệ. Không thể dùng package-private giữa hai package chỉ vì chúng có cùng tiền tố.

## 10. Tránh lạm dụng protected và kế thừa

protected thường được thêm để “dự phòng” khả năng mở rộng, nhưng mỗi protected method hoặc field có thể trở thành một điểm mà subclass bên ngoài phụ thuộc. Khi thay đổi thứ tự gọi method, trạng thái hoặc bất biến của lớp cha, các subclass có thể bị ảnh hưởng.

Ví dụ:

~~~java
public class BaseOrderProcessor {
    protected Order currentOrder;

    protected void validate() {
        // Quy tắc mặc định
    }

    public void process(Order order) {
        this.currentOrder = order;
        validate();
        save();
    }

    protected void save() {
        // Lưu mặc định
    }
}
~~~

Subclass có thể phụ thuộc vào field currentOrder và thứ tự validate() rồi save(). Một thay đổi nội bộ trong lớp cha có thể phá vỡ subclass mà không thay đổi API public.

Nếu điểm biến thể là một chiến lược có thể thay thế, composition thường rõ ràng hơn:

~~~java
public interface OrderValidationPolicy {
    void validate(Order order);
}

public final class OrderProcessor {
    private final OrderValidationPolicy validation;

    public OrderProcessor(OrderValidationPolicy validation) {
        this.validation = validation;
    }

    public void process(Order order) {
        validation.validate(order);
        // Thực hiện các bước tiếp theo
    }
}
~~~

Lớp chính không cần mở field hoặc hook cho subclass. Hành vi biến thể được cung cấp qua hợp đồng và có thể được kiểm thử độc lập.

Không phải mọi protected đều sai. Nó phù hợp khi lớp được thiết kế có chủ đích cho kế thừa, có hợp đồng hook rõ ràng và các subclass có thể tuân thủ hợp đồng đó. Nếu không có nhu cầu mở rộng đã xác định, hãy bắt đầu với phạm vi hẹp hơn.

## 11. Package và access modifier không phải cơ chế bảo mật

Access modifier là cơ chế kiểm soát truy cập ở cấp ngôn ngữ và thiết kế API. Nó giúp ngăn code thông thường phụ thuộc trực tiếp vào chi tiết nội bộ, nhưng không thay thế kiểm soát bảo mật, phân quyền người dùng, bảo vệ secret hoặc sandbox.

Không dùng private để giả định dữ liệu không thể bị đọc bởi công cụ debug, reflection được cấp quyền hoặc mã chạy trong cùng tiến trình. Không dùng package-private để thay thế authorization cho endpoint hoặc dữ liệu nhạy cảm.

Hãy dùng access modifier để làm rõ hợp đồng và đóng gói. Dùng cơ chế bảo mật phù hợp ở ranh giới hệ thống, dữ liệu và tiến trình.

## 12. Kiểm thử và duy trì ranh giới package

Khi giới hạn truy cập đúng, test cũng cần được tổ chức hợp lý:

- Unit test của package có thể đặt cùng package để kiểm tra package-private collaborator khi cần.
- Test public API từ package khác để xác nhận consumer chỉ dùng được hợp đồng đã công bố.
- Test adapter qua interface hoặc contract test thay vì truy cập field nội bộ.
- Tránh nâng một method từ private/package-private lên public chỉ để test trực tiếp implementation detail.
- Dùng module test hoặc test fixture có chủ đích nếu cần kiểm tra package boundary.

Nếu test buộc phải truy cập nhiều chi tiết private, hãy xem lại liệu lớp có quá nhiều trách nhiệm hay không. Có thể tách một collaborator có hợp đồng thực sự cần thiết, nhưng không nên mở API chỉ để làm test tiện hơn.

Một cách review hữu ích là tìm những thành viên public/protected không cần thiết:

- Có public field nào có thể chuyển thành private và cung cấp hành vi thay vì setter tùy ý không?
- Có class public nào chỉ được dùng trong một package không?
- Có constructor public nào cho phép tạo trạng thái không hợp lệ không?
- Có protected hook nào chưa có subclass thực sự sử dụng không?
- Có package con nào bị hiểu nhầm là cùng package không?
- Có kiểu framework hoặc ORM nào bị lộ qua public API không?

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Để mọi lớp và method là public | Bề mặt API lớn, caller phụ thuộc vào implementation | Dùng mức truy cập hẹp nhất cần thiết |
| Nghĩ package con truy cập package-private của package cha | Lỗi biên dịch và cấu trúc phụ thuộc sai | Nhớ mỗi package là một namespace truy cập riêng |
| Dùng protected như public | Mở rộng bề mặt kế thừa và ràng buộc subclass | Chỉ mở hook có hợp đồng rõ |
| Công khai constructor để tiện tạo object | Caller có thể tạo trạng thái không hợp lệ | Factory method hoặc constructor hạn chế |
| Đặt helper ở package khác rồi nâng thành public chỉ để gọi | Chi tiết nội bộ trở thành API | Gom collaborator vào package phù hợp hoặc tạo port thực sự |
| Tạo quá nhiều package nhỏ | Khó theo dõi cộng tác và tăng cấu hình | Nhóm theo trách nhiệm và lý do thay đổi |
| Coi access modifier là bảo mật | Tạo cảm giác an toàn sai | Dùng authorization và security boundary riêng |
| Export mọi package trong module | Module mất khả năng đóng gói | Chỉ exports package API; opens theo nhu cầu reflection |
| Đổi private thành public để test | Test gắn với implementation detail | Test qua hành vi hoặc đặt test trong package phù hợp |

## 14. Quy trình thiết kế package và phạm vi truy cập

Khi tạo mới hoặc tái cấu trúc một package, có thể thực hiện:

1. **Xác định consumer.** Package này phục vụ những package hoặc module nào?
2. **Chọn hợp đồng công khai.** Liệt kê use case, port và kiểu dữ liệu mà consumer thực sự cần.
3. **Giữ implementation nội bộ.** Dùng package-private cho cộng tác viên cùng package; dùng private cho trạng thái và chi tiết của lớp.
4. **Đánh giá nhu cầu kế thừa.** Chỉ dùng protected khi subclass là một điểm mở rộng được hỗ trợ.
5. **Giới hạn khởi tạo.** Dùng constructor hoặc factory có mức truy cập phù hợp để bảo vệ bất biến.
6. **Kiểm tra package boundary.** Không dựa vào quan niệm package con là package cha; xem xét cấu trúc theo tính năng.
7. **Xem xét module descriptor.** Nếu dùng JPMS, chỉ exports package API và opens package cần reflection.
8. **Kiểm thử từ hai phía.** Kiểm tra cộng tác nội bộ và xác nhận caller bên ngoài chỉ dùng public contract.
9. **Rà soát API theo thay đổi.** Trước khi mở rộng access, xác định số caller mới và cam kết tương thích phải duy trì.

Checklist review:

- Mỗi public type có consumer thực sự cần dùng từ package khác không?
- Field mutable có được giữ private không?
- Helper nội bộ có thể là package-private không?
- Constructor có cho phép tạo trạng thái hợp lệ không?
- Protected member có hợp đồng mở rộng và test cho subclass không?
- Package đã gom đúng những lớp cộng tác cùng trách nhiệm chưa?
- Package con có đang bị nhầm là cùng package không?
- Public API có làm lộ entity ORM, SDK hoặc chi tiết triển khai không?
- Module có export đúng package và mở reflection ở phạm vi tối thiểu không?

## 15. Kết luận

Package và access modifier là công cụ cơ bản để kiểm soát bề mặt cộng tác trong Java. private bảo vệ trạng thái và chi tiết của lớp; package-private cho phép các lớp trong cùng package phối hợp; protected mở rộng có kiểm soát cho subclass; public công bố hợp đồng cho caller bên ngoài. Với top-level type, Java chỉ cho phép public hoặc package-private.

Hãy tổ chức package theo trách nhiệm, giữ API nhỏ và chỉ công khai những gì consumer thực sự cần. Kết hợp access modifier với Dependency Inversion, Dependency Injection và module boundary khi phù hợp sẽ giảm số thành phần phụ thuộc vào implementation, giúp thay đổi nội bộ ít lan truyền và giữ hợp đồng cộng tác rõ ràng.
