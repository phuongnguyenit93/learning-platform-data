# Chọn mức phân chia theo phạm vi thay đổi thực tế

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Ranh giới và gắn kết**. Module hướng dẫn thiết kế thành phần liên kết lỏng để hạn chế tác động dây chuyền khi thay đổi triển khai, đồng thời giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt và sử dụng encapsulation, Dependency Inversion, dependency injection cùng kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào việc chọn mức phân chia module dựa trên những phần thực sự thay đổi cùng nhau.

## 1. Vì sao mức phân chia cần phản ánh phạm vi thay đổi?

Một hệ thống có thể được chia thành lớp, package, module, tiến trình hoặc dịch vụ. Câu hỏi quan trọng không chỉ là có bao nhiêu thành phần, mà là khi một yêu cầu thay đổi xuất hiện thì những phần nào cần được hiểu, sửa, kiểm thử và phát hành cùng nhau.

Nếu hai phần thường xuyên thay đổi vì cùng một quy tắc nghiệp vụ, đặt chúng ở hai ranh giới độc lập có thể khiến một thay đổi nhỏ phải đi qua nhiều module, nhiều hợp đồng và nhiều đợt triển khai. Ngược lại, nếu hai phần thay đổi vì những lý do khác nhau nhưng bị gom vào cùng một module, một thay đổi cục bộ có thể buộc nhóm phải đọc, kiểm thử hoặc phát hành cả phần không liên quan.

**Mức phân chia phù hợp** là mức giữ các quyết định thường thay đổi cùng nhau trong một phạm vi có trách nhiệm rõ ràng, đồng thời giữ các quyết định thay đổi độc lập sau những hợp đồng ổn định. Cách chia này giúp giảm số ranh giới phải vượt qua cho một thay đổi, giới hạn ảnh hưởng ngoài ý muốn và làm cho trách nhiệm của mỗi module dễ hiểu.

Không có một kích thước module lý tưởng cho mọi hệ thống. Một module có thể gồm vài lớp hoặc nhiều package; một năng lực nghiệp vụ có thể nằm trong một module của monolith hoặc một dịch vụ riêng. Kích thước nên xuất phát từ bằng chứng về thay đổi, quyền sở hữu dữ liệu, quy tắc nghiệp vụ và nhu cầu triển khai.

## 2. Gắn kết theo phạm vi thay đổi

Gắn kết (cohesion) mô tả mức độ các phần tử bên trong một thành phần cùng phục vụ một mục đích có ý nghĩa. Với góc nhìn thay đổi, các phần tử có gắn kết tốt khi chúng thường được điều chỉnh vì cùng một nguyên nhân hoặc cùng một quy tắc.

Ví dụ, một module định giá đơn hàng có thể chứa:

- Quy tắc áp dụng mã giảm giá.
- Cách tính chiết khấu theo nhóm khách hàng.
- Quy tắc tính thuế trên giá sau chiết khấu.
- Các kiểu dữ liệu nội bộ phục vụ tính toán.
- Kiểm thử cho những quy tắc định giá đó.

Nếu các quy tắc này cùng thay đổi khi chính sách bán hàng thay đổi và cần duy trì một bất biến về tổng tiền, việc đặt chúng gần nhau giúp sửa đổi nhất quán. Các thành phần khác chỉ cần dùng hợp đồng định giá đã công bố.

Một dấu hiệu hữu ích là **các phần tử có cùng lý do thay đổi**. Nguyên tắc này gần với Common Closure Principle (CCP): gom vào cùng một thành phần những lớp có xu hướng thay đổi cùng nhau vì cùng một loại nguyên nhân. Mục tiêu là giới hạn tác động của một loại thay đổi trong một ranh giới.

Tuy nhiên, cùng xuất hiện trong một pull request chưa đủ chứng minh hai phần nên ở cùng module. Chúng có thể được sửa cùng lúc vì một đợt đổi tên, một đợt định dạng hoặc một quyết định tổ chức tạm thời. Cần tìm nguyên nhân nghiệp vụ và bất biến khiến chúng phải thay đổi cùng nhau.

## 3. Phân biệt thay đổi cùng nhau và thay đổi độc lập

Hãy xét một hệ thống thương mại có các phần tính giá, vận chuyển và gửi thông báo.

Giả sử chính sách giảm giá và cách tính thuế thường cùng được điều chỉnh khi doanh nghiệp thay đổi chính sách bán hàng. Trong khi đó, mẫu email xác nhận đơn hàng thay đổi theo chiến dịch marketing, còn thuật toán chọn đơn vị vận chuyển thay đổi theo hợp đồng logistics.

Một cách chia hợp lý có thể là:

| Nhóm trách nhiệm | Lý do thay đổi thường gặp | Mức gắn kết nên cân nhắc |
| --- | --- | --- |
| Định giá | Chính sách chiết khấu, thuế và tổng tiền | Gom các quy tắc cùng duy trì bất biến về giá vào module định giá |
| Vận chuyển | Khu vực phục vụ, bảng giá và nhà cung cấp giao hàng | Tách module vận chuyển với hợp đồng báo giá/giao hàng |
| Thông báo | Nội dung email, SMS và kênh gửi | Tách chính sách nội dung khỏi luồng đặt hàng |
| Đơn hàng | Trạng thái, vòng đời và quy tắc xác nhận/hủy | Sở hữu trạng thái đơn hàng và điều phối nghiệp vụ đặt hàng |

Nếu đặt mẫu email trong module định giá chỉ vì email được gửi sau khi tính tiền, hai trách nhiệm có thể bị khóa vào nhau. Thay đổi nội dung email sẽ chạm vào module định giá dù cách tính tiền không đổi. Nếu tách mọi hàm tính thuế thành dịch vụ từ xa riêng, một thay đổi chính sách bán hàng có thể phải phối hợp nhiều hợp đồng và giao dịch phân tán. Cả hai cách đều có thể làm tăng chi phí thay đổi.

Hãy phân biệt:

- **Cùng thay đổi vì một quy tắc:** dấu hiệu mạnh cho thấy nên đặt gần nhau hoặc có một hợp đồng sở hữu rõ ràng.
- **Thay đổi đồng thời do quy trình phát hành:** chưa chắc có cùng trách nhiệm; có thể chỉ là lựa chọn tổ chức.
- **Thay đổi độc lập và có nhịp riêng:** dấu hiệu cho thấy nên tách trách nhiệm hoặc làm rõ hợp đồng.
- **Chỉ chia sẻ dữ liệu nhưng có quy tắc khác nhau:** cần xem xét quyền sở hữu dữ liệu và mô hình riêng của từng bên, tránh tạo một module dùng chung làm điểm phụ thuộc cho mọi thay đổi.

## 4. Thu thập bằng chứng từ lịch sử thay đổi

Không nên chọn ranh giới chỉ bằng trực giác hoặc sơ đồ tổ chức. Hãy xem xét lịch sử phát triển để nhận biết những phần thường thay đổi cùng nhau và những phần thường thay đổi độc lập.

### 4.1. Xem lịch sử commit và pull request

Tìm các commit hoặc pull request gần đây có liên quan đến một nhóm yêu cầu nghiệp vụ. Ghi nhận file, package và module thường cùng được sửa. Nếu mỗi lần thay đổi chính sách định giá đều phải sửa nhiều file ở các module khác nhau, có thể ranh giới đang cắt qua một nhóm quy tắc liên quan.

Có thể dùng các lệnh Git để khảo sát lịch sử:

```bash
# Xem các file thường xuất hiện trong một commit
git show --stat <commit>

# Xem lịch sử thay đổi của một file
git log --oneline --follow -- path/to/file

# Thống kê các file thường được sửa trong các commit gần đây
git log --name-only --format='--- %h' -n 40
```

Các lệnh trên chỉ cung cấp tín hiệu. Cần lọc các commit định dạng, sinh mã, nâng phiên bản dependency hoặc đổi tên hàng loạt vì chúng có thể làm méo dữ liệu đồng thay đổi.

### 4.2. Phân loại theo nguyên nhân

Với mỗi lần thay đổi, ghi lại yêu cầu hoặc lý do nghiệp vụ, không chỉ danh sách file. Ví dụ:

| Yêu cầu | Thành phần đã sửa | Lý do sửa |
| --- | --- | --- |
| Thay đổi cách tính thuế | Pricing rule, order total test, invoice mapping | Cùng phản ánh quy tắc tổng tiền |
| Đổi màu và nội dung email | Email template, notification renderer | Thay đổi trải nghiệm thông báo |
| Thay nhà vận chuyển | Shipping adapter, credential config | Thay đổi tích hợp nhà cung cấp |
| Thêm trạng thái hoàn tiền | Order state, payment workflow, audit event | Cùng thay đổi vòng đời và bất biến hoàn tiền |

Khi nhiều phần thay đổi cùng một lý do qua nhiều lần phát hành, đó là bằng chứng tốt hơn một lần sửa đồng thời.

### 4.3. Kết hợp dữ liệu định lượng và hiểu biết nghiệp vụ

Có thể lập ma trận đồng thay đổi (co-change matrix): hàng và cột là file hoặc module; mỗi ô ghi số lần hai phần cùng thay đổi trong một tập commit đã chọn. Cụm có mức đồng thay đổi cao có thể gợi ý một ranh giới chưa phù hợp.

Không nên xem số lần đồng thay đổi là kết luận tự động. Hai module có thể cùng thay đổi vì chúng đang vi phạm một hợp đồng chung, hoặc vì một nhóm thường chỉnh chúng trong cùng pull request để tiện review. Cần xác nhận với người hiểu nghiệp vụ rằng các thay đổi thực sự có cùng một nguyên nhân.

Ngoài lịch sử Git, có thể dùng:

- Bản đồ năng lực nghiệp vụ và luồng công việc.
- Số liệu về tần suất yêu cầu thay đổi và loại yêu cầu.
- Danh sách consumer của API, event và schema.
- Lịch phát hành, tần suất rollback và các lỗi hồi quy.
- Phản hồi từ nhóm vận hành về các thay đổi thường cần phối hợp.
- Quyền sở hữu dữ liệu và các bất biến phải được duy trì nguyên tử.

## 5. Xác định mức phân chia phù hợp

Phạm vi thay đổi có thể được xử lý ở nhiều cấp độ. Hãy chọn cấp nhỏ nhất đủ để bảo vệ một trách nhiệm, nhưng không tạo thêm ranh giới khiến một thay đổi thông thường phải phối hợp không cần thiết.

### 5.1. Cấp lớp và hàm

Chọn cấp lớp hoặc hàm khi phần thay đổi là một chi tiết triển khai cục bộ, có một trách nhiệm rõ và không cần hợp đồng độc lập. Ví dụ, thay thuật toán sắp xếp nội bộ có thể chỉ cần sửa một lớp và kiểm thử của lớp đó.

Nếu một lớp liên tục thay đổi vì nhiều lý do khác nhau, chẳng hạn vừa định dạng email, vừa tính chiết khấu, vừa ghi dữ liệu, trách nhiệm của nó có thể quá rộng. Tách các trách nhiệm đó giúp thay đổi một chính sách ít ảnh hưởng phần khác.

### 5.2. Cấp module hoặc package

Đây thường là mức phù hợp để gom các quy tắc, kiểu dữ liệu và kiểm thử cùng thay đổi vì một năng lực nghiệp vụ. Module nên có API nhỏ, sở hữu dữ liệu và bất biến của nó, đồng thời che giấu cấu trúc nội bộ.

Ví dụ, module `pricing` sở hữu `PriceCalculator`, quy tắc giảm giá, thuế và các kiểu dữ liệu định giá. Module `orders` gọi một hợp đồng như `PricingService.quote()` và sử dụng kết quả đã được định nghĩa. Module `orders` không cần biết nội bộ module `pricing` có bao nhiêu lớp hoặc thuật toán.

### 5.3. Cấp tiến trình hoặc dịch vụ triển khai độc lập

Tách thành dịch vụ riêng chỉ nên cân nhắc khi có nhu cầu độc lập có ý nghĩa: phát hành riêng, mở rộng tải riêng, quyền sở hữu dữ liệu riêng, yêu cầu cô lập lỗi hoặc ranh giới tổ chức và vận hành rõ ràng. Việc hai phần có thể được đóng gói thành hai tiến trình không có nghĩa chúng nên tách ngay.

Khi một thay đổi nghiệp vụ thường phải cập nhật hai dịch vụ trong cùng một giao dịch hoặc cùng một đợt phát hành, ranh giới dịch vụ có thể đang cắt qua một bất biến cần được bảo vệ cùng nhau. Gộp lại thành một module trong cùng tiến trình có thể giảm chi phí phối hợp. Ngược lại, nếu hai năng lực có nhịp thay đổi, yêu cầu tải và quyền sở hữu dữ liệu độc lập, một ranh giới dịch vụ rõ ràng có thể hợp lý.

| Mức phân chia | Khi phù hợp | Chi phí cần cân nhắc |
| --- | --- | --- |
| Hàm/lớp | Một chi tiết nội bộ, một trách nhiệm nhỏ | Quản lý phụ thuộc và API lớp |
| Module/package | Một nhóm quy tắc thay đổi cùng nhau, cần encapsulation | Ranh giới import, API nội bộ và quyền sở hữu |
| Tiến trình/dịch vụ | Cần phát hành, mở rộng, dữ liệu hoặc cô lập vận hành độc lập | Mạng, timeout, retry, quan sát, triển khai và nhất quán phân tán |

## 6. Dùng phạm vi thay đổi để đánh giá gắn kết và liên kết

Gắn kết và liên kết là hai mặt cần xem xét cùng nhau. Module có gắn kết cao tập trung vào một mục đích hoặc một nhóm quy tắc có lý do thay đổi gần nhau. Liên kết thấp giúp module khác sử dụng khả năng đó qua hợp đồng mà không cần biết chi tiết nội bộ.

Một cách đánh giá thực tế là hỏi:

1. Nếu quy tắc này thay đổi, những phần nào bắt buộc phải thay đổi để duy trì tính đúng đắn?
2. Những phần nào chỉ thay đổi vì chúng đang biết quá nhiều về nội bộ của nhau?
3. Những phần nào có thể thay đổi độc lập mà không làm vi phạm bất biến nghiệp vụ?
4. Hợp đồng nào cần giữ ổn định để các phần còn lại không phải cập nhật?

Nếu hai phần cần cùng thay đổi để duy trì một bất biến, hãy cân nhắc đặt chúng trong cùng module hoặc để một module sở hữu quy tắc và cung cấp thao tác nguyên tử. Nếu hai phần chỉ cần trao đổi một kết quả đã ổn định, có thể đặt ở hai module khác nhau và giao tiếp qua abstraction.

Ví dụ, việc xác nhận đơn hàng và giữ tồn kho có thể cần phối hợp theo một quy trình nghiệp vụ. Không nhất thiết phải đặt toàn bộ kho và đơn hàng trong một module, nhưng cần xác định rõ ai sở hữu trạng thái giữ hàng, ai quyết định xác nhận và cách xử lý khi một bước thất bại. Một hợp đồng command/event rõ ràng giúp giới hạn hiểu biết giữa các module trong khi vẫn biểu đạt đúng quy trình.

## 7. Nhận diện dấu hiệu phân chia sai

### 7.1. Một thay đổi nhỏ chạm quá nhiều module

Nếu thay đổi một quy tắc nghiệp vụ đơn giản luôn cần sửa nhiều module, hãy kiểm tra xem quy tắc đó có bị phân tán hoặc dữ liệu nội bộ có bị chia sẻ không cần thiết. Ví dụ, chính sách thuế được sao chép trong checkout, invoice và reporting có thể khiến mỗi nơi diễn giải khác nhau.

Hướng xử lý có thể là tạo module sở hữu quy tắc, cung cấp hợp đồng dùng chung có ý nghĩa và để các bên khác tiêu thụ kết quả. Không nên lập tức tạo một dịch vụ mạng mới; trước hết hãy xác định ranh giới trong mã nguồn và quyền sở hữu nghiệp vụ.

### 7.2. Một module thay đổi vì quá nhiều lý do

Nếu một module thường xuyên bị sửa bởi các yêu cầu không liên quan, chẳng hạn thay đổi mẫu email, quy tắc vận chuyển và chính sách hoàn tiền, module có thể đang gom nhiều trách nhiệm. Hãy tách theo nhóm lý do thay đổi và xác định API giữa chúng.

### 7.3. Hợp đồng nội bộ thay đổi liên tục

Nếu mỗi thay đổi triển khai buộc consumer sửa theo, hợp đồng có thể đang phơi bày chi tiết nội bộ. Các dấu hiệu gồm consumer truy cập trực tiếp bảng dữ liệu, dùng kiểu ORM, dựa vào enum nội bộ hoặc hiểu mã lỗi của thư viện. Encapsulation và adapter có thể tạo ranh giới ổn định hơn.

### 7.4. Nhiều lớp trung gian nhưng không giảm tác động

Tách nhiều package hoặc interface mà các phần vẫn phải thay đổi đồng thời không cải thiện khả năng bảo trì. Ranh giới chỉ hữu ích khi nó thể hiện một trách nhiệm và một hợp đồng có thể duy trì độc lập. Nếu hai module luôn cùng phát hành, cùng thay đổi vì một quy tắc và không có nhu cầu vận hành độc lập, có thể nên xem lại mức chia.

## 8. Ví dụ thiết kế module định giá

Giả sử ban đầu một lớp `OrderManager` vừa xử lý trạng thái đơn hàng, vừa tính giảm giá, thuế và gửi email:

```ts
class OrderManager {
  async complete(order: Order): Promise<void> {
    const discount = this.calculateDiscount(order);
    const tax = this.calculateTax(order.subtotal - discount);
    order.total = order.subtotal - discount + tax;
    order.status = "completed";
    await this.repository.save(order);
    await this.emailClient.sendReceipt(order);
  }

  private calculateDiscount(order: Order): number {
    // Quy tắc chiết khấu
    return 0;
  }

  private calculateTax(amount: number): number {
    // Quy tắc thuế
    return amount * 0.1;
  }
}
```

Lớp này thay đổi khi chính sách giảm giá đổi, khi thuế đổi, khi quy trình trạng thái đơn hàng đổi và khi mẫu email đổi. Các lý do thay đổi khác nhau đã bị gom vào một nơi.

Ta có thể tách module theo trách nhiệm và phạm vi thay đổi:

```ts
type PriceQuote = {
  subtotal: Money;
  discount: Money;
  tax: Money;
  total: Money;
};

interface PricingPort {
  quote(order: OrderDraft): Promise<PriceQuote>;
}

interface ReceiptNotifier {
  sendReceipt(receipt: OrderReceipt): Promise<void>;
}

class OrderApplicationService {
  constructor(
    private readonly pricing: PricingPort,
    private readonly orders: OrderRepository,
    private readonly notifier: ReceiptNotifier,
  ) {}

  async complete(order: OrderDraft): Promise<void> {
    const quote = await this.pricing.quote(order);
    const completed = Order.complete(order, quote);
    await this.orders.save(completed);
    await this.notifier.sendReceipt(OrderReceipt.from(completed));
  }
}
```

Module định giá sở hữu quy tắc tính chiết khấu và thuế. Module đơn hàng sở hữu vòng đời và trạng thái đơn hàng. Module thông báo sở hữu việc chuyển nội dung biên nhận đến kênh gửi. `OrderApplicationService` điều phối use case qua các hợp đồng có ý nghĩa.

Ví dụ này không khẳng định ba module phải là ba microservice. Chúng có thể là ba package trong cùng một ứng dụng. Nếu chính sách giá và trạng thái đơn hàng cần cùng một transaction, cần thiết kế ranh giới và luồng dữ liệu để bảo toàn tính nhất quán; việc tách module không được làm mất bất biến đó.

## 9. Quy trình chọn hoặc điều chỉnh ranh giới

Có thể dùng quy trình sau khi thiết kế mới hoặc xem xét một module đang khó bảo trì:

1. **Liệt kê các loại thay đổi thực tế:** lấy ví dụ từ yêu cầu, lỗi và pull request gần đây. Ghi nguyên nhân nghiệp vụ của từng thay đổi.
2. **Nhóm các phần thường thay đổi cùng lý do:** xem xét quy tắc, dữ liệu, kiểm thử và tác dụng phụ cần thay đổi cùng nhau để giữ đúng nghiệp vụ.
3. **Tìm các phần thay đổi độc lập:** xác định nơi có chủ sở hữu, lịch phát hành, quy tắc hoặc mức tải khác nhau.
4. **Vẽ ranh giới hiện tại:** xác định module nào sở hữu dữ liệu và bất biến nào; ai gọi ai; kiểu dữ liệu và chi tiết triển khai nào đang đi qua ranh giới.
5. **Đề xuất mức phân chia:** chọn lớp, module/package hay dịch vụ dựa trên nhu cầu thay đổi và vận hành. Nêu rõ lợi ích và chi phí của mỗi ranh giới mới.
6. **Định nghĩa hợp đồng:** công bố thao tác, dữ liệu, lỗi, điều kiện hoàn tất và quy tắc tương thích cần thiết. Giữ chi tiết nội bộ bên trong module.
7. **Kiểm tra các luồng thay đổi đại diện:** mô phỏng một thay đổi chính sách, một thay đổi tích hợp và một thay đổi nội bộ. Đếm số module phải sửa, kiểm thử và triển khai.
8. **Thực hiện từng bước và quan sát:** refactor theo lát cắt nhỏ, giữ kiểm thử hành vi, theo dõi co-change và điều chỉnh ranh giới khi có bằng chứng mới.

Ranh giới là một giả thuyết thiết kế có thể được đánh giá lại. Khi sản phẩm, quy mô nhóm hoặc yêu cầu vận hành thay đổi, phạm vi thay đổi thực tế cũng có thể thay đổi theo.

## 10. Những điều cần tránh khi phân chia

**Chia theo số dòng hoặc số lớp:** kích thước nhỏ không tự động tạo ra gắn kết. Một module rất nhỏ nhưng chỉ chuyển tiếp lời gọi có thể tăng số khái niệm và số lần phải điều hướng mã nguồn.

**Chia theo cấu trúc tổ chức:** mỗi nhóm có một thư mục riêng không đảm bảo ranh giới nghiệp vụ hợp lý. Nếu một thay đổi luôn cần hai nhóm phối hợp vì cùng sở hữu một quy tắc, cần xem lại quyền sở hữu và hợp đồng.

**Chia theo danh từ trong miền nghiệp vụ một cách máy móc:** không phải mọi danh từ đều cần một module hoặc dịch vụ riêng. Hãy tìm quy tắc, vòng đời và lý do thay đổi thực tế.

**Gom tất cả thứ dùng chung vào common/shared:** module dùng chung có thể trở thành điểm phụ thuộc của toàn hệ thống. Một thay đổi nhỏ trong đó có thể buộc nhiều module cập nhật. Chỉ đặt ở phần dùng chung những abstraction thực sự ổn định và có ngữ nghĩa rõ.

**Tách dịch vụ chỉ để giảm phụ thuộc mã nguồn:** dịch vụ từ xa thêm phụ thuộc mạng, timeout, retry, giám sát và nhất quán phân tán. Nếu hai phần vẫn phải thay đổi và phát hành cùng nhau, một module nội bộ có thể phù hợp hơn.

**Tối ưu theo lịch sử ngắn hạn:** một đợt tái cấu trúc hoặc một dự án đặc biệt có thể tạo ra mẫu đồng thay đổi tạm thời. Hãy dùng nhiều loại bằng chứng và xác nhận nguyên nhân trước khi thay đổi ranh giới.

## 11. Tiêu chí tự đánh giá

Một mức phân chia phù hợp thường đáp ứng các câu hỏi sau:

- Các phần tử trong module có cùng phục vụ một năng lực hoặc một nhóm quy tắc thay đổi cùng lý do không?
- Module có sở hữu rõ dữ liệu, trạng thái và bất biến của mình không?
- Những phần thay đổi độc lập có thể được sửa mà không phải hiểu hoặc kiểm thử toàn bộ module khác không?
- Hợp đồng công khai có đủ nhỏ và ổn định để che giấu chi tiết nội bộ không?
- Một thay đổi đại diện cần sửa bao nhiêu module, kiểm thử bao nhiêu ranh giới và triển khai bao nhiêu thành phần?
- Nếu tách thành dịch vụ, có nhu cầu độc lập về triển khai, tải, dữ liệu hoặc cô lập lỗi đủ lớn để bù chi phí vận hành không?
- Quyết định phân chia có dựa trên bằng chứng lịch sử và quy tắc nghiệp vụ, hay chỉ dựa trên sở thích hoặc sơ đồ tổ chức?
- Có thể điều chỉnh ranh giới dần dần khi mẫu thay đổi thực tế khác với dự đoán ban đầu không?

## 12. Kết luận

Chọn mức phân chia theo phạm vi thay đổi thực tế nghĩa là giữ những phần thường thay đổi vì cùng một lý do trong một ranh giới có trách nhiệm, đồng thời tách những phần có lý do thay đổi độc lập sau các hợp đồng rõ ràng. Lịch sử commit, yêu cầu nghiệp vụ, đồ thị phụ thuộc, quyền sở hữu dữ liệu và nhu cầu triển khai là những nguồn bằng chứng để xác định ranh giới.

Một thiết kế tốt không được đo bằng số lượng module hay dịch vụ. Nó được thể hiện qua việc thay đổi một quy tắc có thể được thực hiện ở đúng nơi sở hữu quy tắc đó, với phạm vi kiểm thử và phối hợp hợp lý, trong khi các thành phần khác tiếp tục cộng tác qua hợp đồng ổn định.
