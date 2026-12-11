# Quản lý ngoại lệ kiến trúc có lý do và phạm vi rõ ràng

**Chương:** Hướng phụ thuộc  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Quy tắc hướng phụ thuộc giúp các thành phần giữ ranh giới ổn định. Chẳng hạn, logic nghiệp vụ có thể định nghĩa chính sách và hợp đồng; lớp tích hợp bên ngoài triển khai các hợp đồng đó. Nhờ vậy, thay đổi ở framework, database hoặc nhà cung cấp ít buộc miền nghiệp vụ phải thay đổi theo.

Trong thực tế, một số ràng buộc kỹ thuật hoặc giai đoạn chuyển đổi có thể khiến hệ thống cần một phụ thuộc đi ngược quy tắc kiến trúc. Ví dụ, framework yêu cầu một lớp kế thừa kiểu cơ sở của framework, một module legacy chưa thể di chuyển ngay, hoặc một composition root cần biết cả implementation bên ngoài lẫn abstraction bên trong để nối các thành phần.

Một ngoại lệ có thể chấp nhận được nếu nó có lý do cụ thể, phạm vi nhỏ, người chịu trách nhiệm và cách kiểm soát. Nếu chỉ thêm một dòng miễn trừ rộng vào kiểm tra kiến trúc, phụ thuộc đặc biệt có thể lan ra nhiều module và dần trở thành cấu trúc mặc định. Bài học này trình bày cách phân biệt ngoại lệ có chủ đích với vi phạm tùy tiện, ghi nhận quyết định, giới hạn phạm vi và giữ khả năng loại bỏ hoặc rà soát ngoại lệ theo thời gian.

## 1. Quy tắc kiến trúc và ngoại lệ kiến trúc

Một quy tắc kiến trúc mô tả những phụ thuộc được phép tồn tại trong hệ thống. Ví dụ:

- miền nghiệp vụ không import framework web hoặc ORM;
- module Application điều phối use case và phụ thuộc vào hợp đồng do nó cần;
- Infrastructure triển khai repository, gateway và adapter cho hệ thống ngoài;
- module của một miền không truy cập trực tiếp bảng nội bộ của miền khác;
- các module cùng tầng không tạo phụ thuộc vòng.

Quy tắc này bảo vệ khả năng thay đổi độc lập. Khi một module nghiệp vụ import trực tiếp SDK thanh toán, thay đổi SDK có thể lan vào logic nghiệp vụ. Khi hai module phụ thuộc vòng, việc kiểm thử, triển khai và thay đổi trách nhiệm của chúng trở nên khó khăn.

**Ngoại lệ kiến trúc** là một phụ thuộc cụ thể được cho phép dù nó không tuân theo quy tắc chung. Ngoại lệ không có nghĩa là bỏ quy tắc cho toàn bộ tầng hoặc package. Nó là một quyết định có giới hạn, có giải thích và có cơ chế giám sát.

Ví dụ, nếu một lớp persistence phải kế thừa base class của ORM, có thể cho phép đúng module persistence phụ thuộc vào ORM. Điều đó không đồng nghĩa mọi entity nghiệp vụ đều được phép import ORM. Một lựa chọn khác là tạo persistence model riêng và ánh xạ sang domain model để không cần ngoại lệ trong miền nghiệp vụ.

## 2. Vì sao hệ thống cần một số ngoại lệ?

Ngoại lệ thường xuất hiện từ các tình huống có ràng buộc thực tế:

### 2.1. Ràng buộc của framework hoặc nền tảng

Framework có thể yêu cầu một entry point, annotation, base class hoặc interface cụ thể. Ví dụ, lớp điều khiển được framework phát hiện theo convention, lớp migration kế thừa API của công cụ database, hoặc adapter cần triển khai callback mà nền tảng gọi.

Thông thường, chi tiết framework nên được giữ ở adapter hoặc composition root. Nếu framework buộc một lớp ở vị trí khác phải phụ thuộc vào nó, hãy giới hạn ngoại lệ ở lớp tích hợp đó và cung cấp mô hình chuyển đổi sang hợp đồng nội bộ.

### 2.2. Tích hợp với hệ thống cũ

Một hệ thống legacy có thể chưa có API ổn định, hoặc dữ liệu cũ chỉ có thể được truy cập qua một thư viện đặc thù. Trong thời gian chuyển đổi, một module mới có thể cần gọi adapter tương thích hoặc đọc một cấu trúc cũ.

Ngoại lệ trong trường hợp này nên gắn với lộ trình di chuyển: phần nào đang phụ thuộc, bước nào sẽ thay thế nó và điều kiện nào cho phép xóa ngoại lệ. Nếu không có mốc đánh giá, giải pháp chuyển tiếp có thể tồn tại vô thời hạn.

### 2.3. Composition root và điểm nối phụ thuộc

Nơi khởi tạo ứng dụng cần biết implementation cụ thể để nối chúng với abstraction mà use case sử dụng. Ví dụ, `main` có thể tạo `PostgresOrderRepository`, truyền nó vào `OrderService` và tạo HTTP server.

Đây là phụ thuộc có chủ đích ở biên ứng dụng. Composition root được phép biết các lớp ở nhiều tầng vì nhiệm vụ của nó là lắp ráp hệ thống. Cần giữ quyền này ở một vài điểm khởi tạo, không để mọi module nghiệp vụ tự tạo adapter cụ thể.

### 2.4. Hợp đồng dùng chung có chủ sở hữu rõ

Một số kiểu dữ liệu hoặc schema công bố được nhiều module sử dụng, chẳng hạn `Money`, mã định danh hoặc event `OrderConfirmed`. Phụ thuộc vào hợp đồng ổn định có thể hợp lý nếu nó không kéo theo toàn bộ implementation nội bộ.

Nếu package dùng chung bắt đầu chứa logic nghiệp vụ của nhiều miền, truy cập database hoặc import các framework, nó có thể trở thành một điểm kết dính lớn. Ngoại lệ chia sẻ hợp đồng cần giới hạn nội dung và chủ sở hữu.

### 2.5. Chuyển đổi kiến trúc theo từng bước

Không phải lúc nào cũng có thể thay đổi toàn bộ dependency graph trong một lần phát hành. Một module legacy có thể tạm thời gọi trực tiếp một module khác trong khi nhóm đang tạo facade hoặc port mới.

Trong tình huống đó, ngoại lệ nên chỉ ra module cụ thể, hành vi cần thay thế, người phụ trách và điều kiện hoàn tất. Nếu có thể, hãy đặt một adapter hoặc facade ở ranh giới để ngăn phụ thuộc mới xuất hiện trong các caller khác.

## 3. Phân biệt ngoại lệ có lý do với vi phạm tùy tiện

Một phụ thuộc đi ngược quy tắc chưa tự động là ngoại lệ hợp lệ. Hãy đánh giá nó theo các tiêu chí:

| Tiêu chí | Ngoại lệ có thể chấp nhận | Dấu hiệu vi phạm tùy tiện |
|---|---|---|
| Lý do | Có ràng buộc kỹ thuật hoặc mục tiêu chuyển đổi cụ thể | Chỉ vì tiện, nhanh hoặc tránh thiết kế hợp đồng |
| Phạm vi | Một package, adapter, lớp hoặc dependency edge xác định | Miễn trừ cả tầng hoặc mọi module |
| Quyền sở hữu | Có nhóm hoặc người chịu trách nhiệm | Không ai theo dõi sau khi thêm |
| Tác động | Hiểu rõ điều gì bị ràng buộc và rủi ro phát sinh | Không đánh giá ảnh hưởng tới test, phát hành và thay đổi |
| Kiểm soát | Có test, review hoặc adapter giới hạn tác động | Tắt quy tắc kiểm tra hoặc bỏ qua toàn bộ lỗi |
| Vòng đời | Có thời hạn hoặc chu kỳ rà soát | Không có điều kiện xem xét lại |

Ví dụ: `infrastructure.persistence` import ORM là phụ thuộc phù hợp với trách nhiệm của package. Nếu `domain.orders` import ORM chỉ để dùng một decorator tiện lợi, cần xem liệu decorator có thực sự cần thiết hay có thể đặt trong persistence model. Nếu framework bắt buộc decorator trên entity, hãy ghi nhận đúng lớp và lý do đó, đồng thời đánh giá tác động đến khả năng chạy domain test độc lập.

Một ngoại lệ tốt vẫn có chi phí. Quyết định chấp nhận ngoại lệ phải nêu rõ lợi ích hoặc ràng buộc nào đủ quan trọng để chấp nhận chi phí đó.

## 4. Ví dụ: framework buộc persistence model phụ thuộc ORM

Giả sử ứng dụng có quy tắc: miền nghiệp vụ không phụ thuộc vào ORM. `Order` là domain model chứa quy tắc xác nhận đơn hàng:

```python
from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    status: str

    def confirm(self) -> None:
        if self.status != "draft":
            raise ValueError("only draft orders can be confirmed")
        self.status = "confirmed"
```

ORM yêu cầu lớp lưu trữ kế thừa `OrmModel` và khai báo metadata. Ta có thể tạo persistence model riêng:

```python
class OrderRecord(OrmModel):
    __tablename__ = "orders"

    order_id = Column(String, primary_key=True)
    status = Column(String, nullable=False)


class SqlOrderRepository:
    def get(self, order_id: str) -> Order | None:
        record = session.get(OrderRecord, order_id)
        if record is None:
            return None
        return Order(order_id=record.order_id, status=record.status)

    def save(self, order: Order) -> None:
        record = session.get(OrderRecord, order.order_id)
        if record is None:
            record = OrderRecord(order_id=order.order_id, status=order.status)
            session.add(record)
        else:
            record.status = order.status
```

Trong cách tổ chức này, ORM chỉ xuất hiện ở persistence adapter. Domain model không cần ngoại lệ.

Nếu một framework cụ thể bắt buộc domain entity kế thừa base class của ORM và không thể dùng persistence model riêng trong bối cảnh hiện tại, nhóm có thể ghi nhận ngoại lệ cho đúng lớp entity đó. Phạm vi không nên mở rộng thành quyền import ORM cho toàn bộ package `domain`. Cần có test xác nhận logic nghiệp vụ vẫn chạy mà không cần khởi tạo database, và test tích hợp xác nhận mapping ORM giữ đúng dữ liệu.

Ví dụ này minh họa quyết định ranh giới; các lớp ORM và session cần được thay bằng API thực tế của framework đang dùng.

## 5. Ghi nhận ngoại lệ bằng quyết định có thể rà soát

Một ngoại lệ cần có đủ thông tin để người review sau này hiểu vì sao nó tồn tại. Có thể dùng một ADR (*Architecture Decision Record*) hoặc mục trong architecture exception register.

Một bản ghi nên có các trường:

| Trường | Nội dung cần ghi |
|---|---|
| ID và quy tắc | Mã ngoại lệ và quy tắc kiến trúc liên quan |
| Dependency cụ thể | Module nguồn, module đích, symbol hoặc import cần cho phép |
| Lý do | Ràng buộc kỹ thuật hoặc mục tiêu chuyển đổi khiến ngoại lệ cần thiết |
| Phương án đã cân nhắc | Vì sao adapter, port hoặc thiết kế khác chưa phù hợp |
| Phạm vi | Package, file, lớp hoặc dependency edge được phép |
| Chủ sở hữu | Nhóm chịu trách nhiệm và người liên hệ |
| Rủi ro | Ảnh hưởng tới test, khả năng thay thế, bảo mật và phát hành |
| Kiểm soát | Test, review, mapping hoặc giới hạn quyền truy cập |
| Thời hạn/đánh giá lại | Ngày hết hạn hoặc chu kỳ xem xét |
| Điều kiện đóng | Việc cần hoàn thành để xóa ngoại lệ |

Ví dụ một bản ghi:

```yaml
id: ARCH-EX-014
rule: domain-must-not-depend-on-framework
dependency:
  from: domain.orders.OrderEntity
  to: framework.orm.BaseModel
reason: Framework migration requires this entity base class temporarily.
scope:
  allowed_symbol: domain.orders.OrderEntity
  forbidden_scope_expansion: domain.**
owner: team-orders
controls:
  - domain unit tests run without database initialization
  - ORM mapping integration test
review_date: 2027-03-31
removal_condition: Move ORM metadata to a separate persistence record.
```

Đây là ví dụ minh họa cấu trúc bản ghi, không phải định dạng bắt buộc cho mọi repository. Các trường cần được diễn đạt bằng ngôn ngữ và quy trình mà nhóm có thể duy trì. Tránh ghi lý do chung chung như “technical limitation”; hãy nêu rõ giới hạn nào và vì sao chưa có phương án phù hợp.

## 6. Giới hạn phạm vi ngoại lệ

Phạm vi là yếu tố quyết định ngoại lệ có giữ được kiến trúc hay làm suy yếu quy tắc. Hãy cho phép đúng dependency cần thiết.

### 6.1. Giới hạn theo dependency edge

Nếu quy tắc cấm `domain` phụ thuộc `infrastructure`, đừng bỏ qua toàn bộ package `domain` chỉ vì một entity cần annotation. Xác định chính xác symbol hoặc đường import được cho phép.

Với module hoặc package, ưu tiên allowlist cụ thể. Không nên tạo wildcard như `domain.* -> infrastructure.*` nếu nhu cầu chỉ là một lớp hoặc một adapter.

### 6.2. Giới hạn theo hướng và loại phụ thuộc

Một ngoại lệ cho phép đọc metadata của framework không nên mặc nhiên cho phép gọi database, tạo network client hoặc sử dụng global service locator. Nêu rõ loại dependency được cho phép: kiểu dữ liệu, annotation, base class, API gọi hay runtime resource.

### 6.3. Không để ngoại lệ lan qua API công khai

Nếu một lớp được phép phụ thuộc framework, tránh để kiểu của framework xuất hiện trong hợp đồng mà nhiều module khác sử dụng. Có thể chuyển đổi ở adapter sang kiểu nội bộ hoặc DTO có ngữ nghĩa ổn định.

Ví dụ, thay vì trả `OrmOrderRecord` cho Billing, repository trả `PaymentOrderData` chỉ chứa mã đơn, số tiền, tiền tệ và trạng thái thanh toán đã được xác định. Nhờ vậy, ngoại lệ ở persistence không lan sang caller.

### 6.4. Tách ngoại lệ chuyển tiếp khỏi quy tắc lâu dài

Ngoại lệ tạm thời nên có ngày đánh giá lại hoặc điều kiện đóng. Ngoại lệ lâu dài do framework bắt buộc vẫn cần owner và kiểm tra định kỳ, vì phiên bản framework hoặc kiến trúc có thể thay đổi.

Không nên tự động gia hạn ngoại lệ chỉ vì ngày hết hạn đã đến. Khi đến hạn, owner cần xác nhận lý do còn tồn tại, cập nhật rủi ro và quyết định loại bỏ, thu hẹp hoặc tiếp tục với một quyết định mới.

## 7. Kiểm soát ngoại lệ bằng kiểm thử kiến trúc

Tài liệu quyết định giúp con người hiểu lý do; kiểm thử kiến trúc giúp ngăn phụ thuộc mới xuất hiện ngoài phạm vi được duyệt.

Giả sử dependency graph có các cạnh giữa module. Quy tắc tổng quát cấm mọi cạnh từ `domain` sang `infrastructure` hoặc `framework`. Một ngoại lệ chỉ cho phép cạnh cụ thể `domain.orders.OrderEntity -> framework.orm.BaseModel`.

Kiểm tra có thể được diễn đạt như sau:

```python
FORBIDDEN_PREFIXES = {
    "domain": {"infrastructure", "framework"},
}

APPROVED_EXCEPTION_EDGES = {
    ("domain.orders.OrderEntity", "framework.orm.BaseModel"),
}


def validate_dependencies(dependency_edges):
    violations = []
    for source, target in dependency_edges:
        forbidden = any(
            target == prefix or target.startswith(prefix + ".")
            for prefix in FORBIDDEN_PREFIXES.get(source.split(".")[0], set())
        )
        if forbidden and (source, target) not in APPROVED_EXCEPTION_EDGES:
            violations.append((source, target))
    return violations
```

Đây là minh họa ý tưởng về việc kiểm tra dependency graph; `dependency_edges` cần được lấy từ công cụ phân tích import hoặc build graph của dự án. Một triển khai thực tế cũng cần xác định cách chuẩn hóa tên module và kiểm tra chính xác cạnh được miễn trừ.

Kiểm thử kiến trúc nên xác nhận ít nhất:

1. Quy tắc chung vẫn được áp dụng cho toàn bộ module.
2. Chỉ dependency edge đã ghi nhận mới được miễn trừ.
3. Một import mới trong cùng package nhưng khác symbol vẫn bị phát hiện.
4. Ngoại lệ đã quá hạn hoặc thiếu owner không được xem là hợp lệ.
5. Khi dependency được loại bỏ, allowlist và bản ghi ngoại lệ cũng được xóa.

Nếu công cụ chỉ hỗ trợ miễn trừ theo package, hãy cân nhắc tạo package adapter nhỏ để phạm vi miễn trừ vẫn hẹp. Không nên nới quy tắc toàn cục chỉ vì công cụ hiện tại chưa biểu diễn được một cạnh đơn lẻ.

## 8. Quy trình phê duyệt và rà soát

Quản lý ngoại lệ không cần biến thành thủ tục nặng. Một quy trình ngắn nhưng có đủ bằng chứng thường gồm:

1. **Nêu quy tắc bị vi phạm.** Xác định hướng phụ thuộc mặc định và dependency edge cần thiết.
2. **Mô tả nhu cầu.** Giải thích ràng buộc kỹ thuật hoặc mục tiêu chuyển đổi và hậu quả nếu không cho phép.
3. **So sánh phương án.** Xem xét port, adapter, facade, event, mapping hoặc thay đổi vị trí khởi tạo.
4. **Đánh giá phạm vi.** Xác định đúng package, lớp, symbol và loại dependency được phép.
5. **Ghi owner và kiểm soát.** Chỉ định người chịu trách nhiệm, test kiến trúc và các kiểm thử bù đắp.
6. **Đặt thời hạn hoặc ngày đánh giá.** Ngoại lệ chuyển tiếp cần điều kiện đóng; ngoại lệ dài hạn cần chu kỳ rà soát.
7. **Theo dõi khi thay đổi.** Khi framework, module hoặc dependency graph thay đổi, xem lại lý do và khả năng loại bỏ.
8. **Đóng ngoại lệ.** Xóa dependency, cập nhật kiểm thử và loại bỏ allowlist cùng bản ghi không còn cần thiết.

Những ngoại lệ ảnh hưởng nhiều module, dữ liệu quan trọng hoặc bảo mật cần review ở cấp kiến trúc phù hợp với tổ chức. Một ngoại lệ cục bộ có tác động nhỏ có thể được owner của module và reviewer được chỉ định xác nhận theo quy trình nhẹ hơn.

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách quản lý tốt hơn |
|---|---|---|
| Tắt toàn bộ rule vì một vi phạm | Các phụ thuộc mới không liên quan lọt qua kiểm tra | Giữ rule và cho phép đúng dependency edge |
| Miễn trừ cả package hoặc tầng | Ngoại lệ lan sang nhiều lớp | Thu hẹp tới symbol hoặc adapter cụ thể |
| Ghi lý do “cho tiện” | Không có cơ sở đánh giá chi phí và phương án khác | Ghi ràng buộc và tác động cụ thể |
| Không có owner | Không ai chịu trách nhiệm xem lại | Gắn nhóm sở hữu và người liên hệ |
| Ngoại lệ tạm thời không có hạn | Giải pháp chuyển tiếp trở thành vĩnh viễn | Đặt ngày review và điều kiện loại bỏ |
| Chỉ ghi ADR nhưng không kiểm tra tự động | Code mới có thể mở rộng vi phạm mà không ai nhận ra | Đồng bộ bản ghi với architecture test/allowlist |
| Kiểm tra tự động nhưng không có giải thích | Người phát triển không hiểu vì sao ngoại lệ tồn tại | Liên kết test, mã ngoại lệ và ADR |
| Giữ allowlist sau khi đã sửa dependency | Quy tắc bị nới lỏng không cần thiết | Xóa miễn trừ cùng thay đổi loại bỏ phụ thuộc |

## 10. Checklist cho một ngoại lệ kiến trúc

Trước khi chấp nhận, hãy xác nhận:

- Quy tắc hướng phụ thuộc nào đang bị vi phạm?
- Dependency cụ thể từ module, lớp hoặc symbol nào tới đâu?
- Lý do kỹ thuật hoặc mục tiêu chuyển đổi có thể kiểm chứng là gì?
- Đã cân nhắc port, adapter, facade hoặc mapping chưa?
- Có thể thu hẹp phạm vi tới một package hoặc symbol không?
- Kiểu hoặc API của framework có bị lộ sang caller khác không?
- Ai sở hữu ngoại lệ và ai review nó?
- Có kiểm thử kiến trúc ngăn mở rộng ngoài phạm vi không?
- Ngoại lệ có ngày đánh giá hoặc điều kiện loại bỏ không?
- Khi ngoại lệ kết thúc, bản ghi và allowlist sẽ được dọn cùng thay đổi như thế nào?

Nếu không thể trả lời những câu hỏi cốt lõi về lý do, phạm vi và owner, chưa nên thêm miễn trừ vào công cụ kiểm tra. Trước hết hãy làm rõ dependency cần thiết và tìm cách cô lập nó.

## 11. Kết luận

Quy tắc hướng phụ thuộc bảo vệ ranh giới giữa chính sách nghiệp vụ và chi tiết triển khai. Một số ràng buộc của framework, hệ thống legacy hoặc quá trình chuyển đổi có thể cần ngoại lệ, nhưng ngoại lệ chỉ an toàn khi có lý do rõ, phạm vi nhỏ, chủ sở hữu và biện pháp kiểm soát.

Hãy ghi nhận ngoại lệ như một quyết định kiến trúc có thể rà soát, giới hạn nó tới dependency cụ thể, kiểm tra tự động các cạnh được phép và đặt thời hạn hoặc điều kiện xem xét lại. Khi nguyên nhân không còn, loại bỏ cả dependency lẫn miễn trừ. Cách quản lý này giữ quy tắc kiến trúc có ý nghĩa trong khi vẫn cho phép hệ thống đáp ứng các ràng buộc thực tế.
