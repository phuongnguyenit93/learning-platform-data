# Nhận diện tham số cờ làm một hàm đảm nhiệm nhiều hành vi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **flag argument** (tham số cờ) là gì và vì sao một tham số `boolean` đôi khi bộc lộ vấn đề về **trách nhiệm** rõ hơn cả số lượng tham số.
- Phát hiện trường hợp một phương thức chuyển giữa **nhiều hành vi hoặc nhiều tác dụng phụ** dựa trên cờ, đặc biệt khi có nhiều cờ tương tác.
- Phân biệt **cờ điều khiển cách thực thi** với **giá trị Boolean thuộc dữ liệu nghiệp vụ**; tránh kết luận rằng mọi tham số `boolean` đều là code smell.
- Thu thập bằng chứng từ **caller, nhánh mã, test, lịch sử thay đổi và chỉ số** trước khi quyết định refactoring.
- Lựa chọn giữa **phương thức có tên riêng, parameter object, enum, strategy** hoặc giữ nguyên API theo ngữ cảnh; bảo toàn hành vi khi chuyển đổi.

## 1. Tham số cờ là gì?

Một **tham số cờ** là tham số mà giá trị của nó được dùng để **chọn cách hàm thực hiện công việc**. Nó thường là `boolean`, nhưng cũng có thể là số nguyên, chuỗi hoặc giá trị enum biểu diễn một chế độ chạy.

Ví dụ:

```java
processOrder(order, true);
processOrder(order, false);
```

Người đọc hai lời gọi này khó biết `true` và `false` có nghĩa là gì nếu chưa mở khai báo phương thức. Hai giá trị có thể đang chọn giữa:

- Tạo bản xem trước và ghi nhận đơn thật.
- Gửi và không gửi email.
- Chạy kiểm tra và bỏ qua kiểm tra.
- Tính toán và đồng thời cập nhật cơ sở dữ liệu.

Nếu giá trị cờ làm hàm chạy **hai quy trình có ý nghĩa khác nhau**, ta có lý do nghi ngờ phương thức đang nhận nhiều trách nhiệm.

Xét một khai báo rõ hơn nhưng vẫn có điểm cần xem xét:

```java
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    // ...
}
```

Tên tham số giúp người đọc hiểu hơn, nhưng không giải quyết câu hỏi quan trọng: **tại sao việc xem trước, phát hành và gửi email lại được điều khiển trong cùng một phương thức?** Chúng có cùng hợp đồng, cùng lý do thay đổi và cùng rủi ro không?

> **Cốt lõi:** tham số cờ chỉ là một *tín hiệu để điều tra*. Smell xuất hiện khi cờ che giấu nhiều ý định, nhiều quy tắc hoặc nhiều tác dụng phụ trong một API khó hiểu và khó thay đổi.

## 2. Vì sao chủ đề này thuộc “Danh sách tham số dài”?

**Long Parameter List** là code smell khi một hàm cần quá nhiều tham số khiến việc gọi, đọc hiểu hoặc bảo đảm tính hợp lệ trở nên khó khăn. Tuy nhiên, nguy cơ không chỉ nằm ở số lượng.

Một phương thức có ba tham số, trong đó hai tham số là cờ điều khiển, có thể gây **nhiều tổ hợp hành vi** hơn một phương thức có sáu tham số dữ liệu rõ nghĩa:

```java
// Nhiều dữ liệu nhưng có thể cùng phục vụ một phép tính.
Money calculateQuote(
    Product product,
    Quantity quantity,
    Region region,
    Currency currency,
    DiscountPolicy discount,
    ShippingPolicy shipping
);

// Ít tham số hơn nhưng hai cờ chọn nhiều luồng khác nhau.
InvoiceDocument generateInvoice(
    Order order,
    boolean preview,
    boolean sendEmail
);
```

Phương thức đầu tiên vẫn cần kiểm tra mức độ gắn kết dữ liệu và khả năng dùng parameter object. Phương thức thứ hai cần điều tra **các hành vi mà caller đang ra lệnh cho hàm thực hiện**.

### “Boolean blindness” — lời gọi không nói rõ ý định

```java
generateInvoice(order, false, true);
generateInvoice(order, true, false);
```

Hai lời gọi có thể gây nhầm lẫn khi đọc pull request. Một lập trình viên có thể vô tình đảo vị trí `preview` và `sendEmail` mà trình biên dịch Java **không báo lỗi**, vì cả hai đều là `boolean`.

Vấn đề tăng khi có nhiều cờ:

- Một cờ Boolean có tối đa **2** giá trị.
- Hai cờ có tối đa **4** tổ hợp.
- Ba cờ có tối đa **8** tổ hợp.
- Năm cờ có tối đa **32** tổ hợp.

Về mặt lý thuyết, `n` cờ Boolean độc lập có `2^n` tổ hợp đầu vào. **Đây là số tổ hợp, không tự động là số nhánh thực thi hay số test bắt buộc.** Nhiều tổ hợp có thể tương đương, bị cấm hoặc không thể xảy ra. Nhưng mỗi tổ hợp cần được **hiểu về ý nghĩa**, đặc biệt với các tác dụng phụ.

## 3. Phân biệt cờ điều khiển và dữ liệu Boolean thông thường

Không phải mọi tham số `boolean` đều là flag argument đáng sửa.

| Ví dụ | Vai trò của Boolean | Đánh giá ban đầu |
| --- | --- | --- |
| `account.setActive(true)` | **Giá trị trạng thái** cần lưu trên đối tượng | Thường là API hợp lý nếu thuộc tính `active` có ý nghĩa rõ |
| `filterByAvailability(items, true)` | **Điều kiện lọc dữ liệu** | Có thể hợp lý; xem tên gọi, caller và khả năng mở rộng |
| `sendInvoice(invoice, true)` | Không rõ “true” nghĩa là gửi gấp, gửi lại hay gửi email? | Đáng xem xét vì lời gọi khó hiểu |
| `generateInvoice(order, true, false)` | Hai cờ chọn giữa xem trước/phát hành và gửi/không gửi | Nghi vấn nhiều hành vi và tổ hợp không hợp lệ |
| `calculateTotal(order, includeTax)` | Tham số chọn cách tính kết quả | Cần xem đó là một biến thể hợp lệ của phép tính hay hai chính sách có vòng đời riêng |
| `deleteFile(path, force)` | Chọn chế độ có hệ quả đáng kể | Cần làm rõ hợp đồng, điều kiện an toàn và cách caller biểu diễn ý định |

**Dữ liệu Boolean:** `customer.isVerified()` có thể là thông tin của khách hàng. Một phương thức nhận `verified` để ghi một thuộc tính vẫn có thể có một trách nhiệm.

**Cờ hành vi:** `save(customer, validateFirst)` yêu cầu phương thức **thực hiện hoặc bỏ qua một quy trình**. Điều này đáng xem xét nếu xác thực là bất biến bắt buộc hoặc việc bỏ qua xác thực tạo ra một hoạt động khác về mặt hợp đồng.

Ngay cả khi tham số là enum, chẳng hạn `process(order, Mode.PREVIEW)` hay `process(order, Mode.ISSUE)`, nó **vẫn có thể là cờ hành vi**. Enum có thể làm lời gọi dễ đọc và an toàn kiểu hơn, nhưng không tự tách các trách nhiệm bị trộn.

## 4. Ví dụ thực tế: tạo hóa đơn bằng hai tham số cờ

Giả sử một ứng dụng ban đầu chỉ cần **xem trước hóa đơn**. Sau đó đội sản phẩm thêm chức năng **phát hành hóa đơn** và **gửi email cho khách**, và cả ba được gom vào cùng một phương thức.

Đoạn Java sau là **minh họa**, giả định `renderer`, `repository` và `mailer` là các phụ thuộc đã có:

```java
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    InvoiceDocument document = renderer.render(order);

    if (!preview) {
        repository.save(document);

        if (sendEmail) {
            mailer.send(order.customerEmail(), document);
        }
    }

    return document;
}
```

Quan sát ngay trong mã:

1. **Luôn render:** dựng tài liệu hóa đơn.
2. **Nếu không phải preview:** ghi hóa đơn vào kho dữ liệu.
3. **Nếu vừa không preview vừa yêu cầu gửi:** gửi email.
4. **Nếu preview và sendEmail cùng đúng:** cờ gửi bị **bỏ qua âm thầm**.

Với hai Boolean, có bốn tổ hợp:

| `preview` | `sendEmail` | Hành vi thực tế của ví dụ | Ý nghĩa với caller |
| --- | --- | --- | --- |
| `true` | `false` | Chỉ tạo tài liệu xem trước | Hợp lý |
| `true` | `true` | Chỉ tạo tài liệu xem trước; **không gửi email** | Có thể gây bất ngờ |
| `false` | `false` | Tạo và lưu hóa đơn | Hợp lý |
| `false` | `true` | Tạo, lưu rồi gửi email | Hợp lý nhưng có thêm tác dụng phụ |

Câu hỏi chẩn đoán không chỉ là “hàm có hai cờ”, mà là: **tại sao `sendEmail=true` không có tác dụng trong chế độ preview, và caller có biết điều đó không?**

Nếu hệ thống thực sự chỉ có **ba hành động hợp lệ** — *xem trước, phát hành, phát hành và gửi* — API hai cờ đã cho phép một tổ hợp dư thừa và dễ hiểu sai.

### Những lý do thay đổi khác nhau đã chen vào cùng hàm

| Mục tiêu nghiệp vụ | Ai hoặc điều gì có thể yêu cầu thay đổi? | Phần mã liên quan |
| --- | --- | --- |
| Xem trước | Thiết kế trải nghiệm người dùng, định dạng bản nháp | Render tài liệu không lưu |
| Phát hành | Quy tắc xác lập chứng từ, lưu trữ, số hóa đơn | Nhánh `!preview`, repository |
| Gửi hóa đơn | Kênh liên lạc, email template, retry | Nhánh `sendEmail`, mailer |
| Toàn bộ | Đảm bảo người dùng gọi đúng hành động | Ý nghĩa tổ hợp hai cờ |

Sự đan xen này có thể mở đường cho **Long Method** khi mỗi nhánh ngày càng lớn, **Large Class** nếu mọi hành vi hóa đơn tích tụ trong một lớp, và **Shotgun Surgery** khi một thay đổi về phát hành phải sửa nhiều đường đi tự cài đặt. Nhưng **chỉ riêng hai cờ chưa đủ chứng minh** tất cả các smell ấy đã có.

## 5. Đọc caller để thấy vấn đề thật

Khả năng đọc lời gọi quan trọng không kém thân phương thức:

```java
generateInvoice(order, true, false);  // Xem trước?
generateInvoice(order, false, false); // Phát hành?
generateInvoice(order, false, true);  // Phát hành và gửi?
generateInvoice(order, true, true);   // Có gửi hay không?
```

Một cuộc điều tra tốt bắt đầu bằng các câu hỏi:

- **Ai gọi?** Controller, hàng đợi, tác vụ nền, giao diện xem trước hay dịch vụ hóa đơn?
- **Giá trị cờ là hằng số hay điều kiện động?** Lời gọi luôn truyền `true` thường cho thấy có thể đặt tên hành động riêng; giá trị động có thể đòi hỏi một điểm phân phối hành động tại tầng điều phối.
- **Các nhánh có cùng đặc tả?** Xem trước có khác hóa đơn đã phát hành về số chứng từ, watermark, chữ ký số hoặc tính pháp lý?
- **Điều gì phải xảy ra trước và sau?** Phải lưu trước khi gửi không? Nếu gửi lỗi thì hóa đơn đã phát hành hay chưa?
- **Tổ hợp nào không hợp lệ?** API có chặn hay âm thầm bỏ qua giá trị cờ?
- **Mỗi người sửa cờ có đang sửa một trách nhiệm khác nhau?** Hãy xem các thay đổi gần đây.

Đừng vội thay thế chữ `true` bằng hằng số:

```java
generateInvoice(order, PREVIEW, DO_NOT_SEND);
```

Tên hằng số có thể giúp đọc hơn nhưng **chưa thay đổi hợp đồng hay cách phân chia trách nhiệm**. Phương thức vẫn phải hiểu và xử lý cùng các tổ hợp cờ.

## 6. Refactoring: chuyển từ cờ sang các thao tác có tên rõ

Nếu ba hành động có ý nghĩa nghiệp vụ riêng, một hướng thường hợp lý là **Replace Parameter with Explicit Methods** (tạo các phương thức công khai thể hiện rõ ý định), giữ phần xử lý thực sự chung ở nơi thích hợp.

### 6.1. Thiết kế lời gọi theo ý định

Thay vì:

```java
generateInvoice(order, true, false);
generateInvoice(order, false, false);
generateInvoice(order, false, true);
```

Caller có thể nói thẳng:

```java
previewInvoice(order);
issueInvoice(order);
issueAndEmailInvoice(order);
```

Ưu điểm:

- Tên phương thức cho biết **hành động** trước khi người đọc mở implementation.
- Không thể vô tình đảo vị trí hai Boolean cùng kiểu.
- Tổ hợp `preview=true, sendEmail=true` không còn là một lựa chọn ở API mới.
- Việc test từng thao tác và tìm caller khi thay đổi trở nên rõ hơn.

### 6.2. Ví dụ tổ chức lại theo đúng hành vi minh họa

Giả sử chức năng `render()` tạo cùng nội dung tài liệu trong cả ba trường hợp ở code cũ, ta có thể viết:

```java
final class InvoiceService {
    private final InvoiceRenderer renderer;
    private final InvoiceRepository repository;
    private final InvoiceMailer mailer;

    InvoiceService(
            InvoiceRenderer renderer,
            InvoiceRepository repository,
            InvoiceMailer mailer
    ) {
        this.renderer = renderer;
        this.repository = repository;
        this.mailer = mailer;
    }

    InvoiceDocument previewInvoice(Order order) {
        return renderer.render(order);
    }

    InvoiceDocument issueInvoice(Order order) {
        InvoiceDocument document = renderer.render(order);
        repository.save(document);
        return document;
    }

    InvoiceDocument issueAndEmailInvoice(Order order) {
        InvoiceDocument document = issueInvoice(order);
        mailer.send(order.customerEmail(), document);
        return document;
    }
}
```

Các khối có tên rõ, và cả ba cùng tái sử dụng công việc tạo tài liệu. `issueAndEmailInvoice()` vẫn có **một trách nhiệm điều phối hành động kết hợp** nếu đó thực sự là một use case của ứng dụng; việc gọi hai dịch vụ không tự động làm nó trở thành Large Method.

**Điều kiện quan trọng:** ví dụ trên chỉ tương đương với đoạn mã cũ trong giả định đã nêu: cùng tài liệu render, cùng thứ tự **render → lưu → gửi**, cùng cách báo lỗi và trả kết quả. Trong hệ thống thật, *preview* có thể không được cấp số hóa đơn; phát hành có thể đòi hỏi giao dịch, chữ ký số và tính duy nhất. Khi đó không nên chia sẻ bừa hàm render nếu nó khiến chứng từ xem trước bị phát hành nhầm.

### 6.3. Chuyển dần caller mà vẫn giữ tương thích

Nếu code cũ là API đang được nhiều nơi gọi, có thể **giữ adapter tạm thời** để bảo toàn hành vi trong quá trình di chuyển:

```java
@Deprecated
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    if (preview) {
        // Giữ nguyên cả tổ hợp preview=true, sendEmail=true:
        // phiên bản cũ không gửi email trong chế độ preview.
        return previewInvoice(order);
    }

    return sendEmail
        ? issueAndEmailInvoice(order)
        : issueInvoice(order);
}
```

Adapter vẫn có cờ trong giai đoạn chuyển đổi, nhưng caller mới có thể dùng API tường minh. Khi tất cả caller đã được chuyển và các test hành vi đạt, mới cân nhắc bỏ adapter theo chính sách tương thích của dự án.

**Không được tự đổi** tổ hợp `preview=true, sendEmail=true` thành “gửi email” hoặc “ném ngoại lệ” trong một lần refactoring nhằm giữ nguyên hành vi. Nếu nhóm muốn cấm tổ hợp đó, cần xác định đây là **thay đổi hợp đồng** và kiểm thử/migrate riêng.

### 6.4. Chia sẻ logic, không chia sẻ sai trách nhiệm

Các thao tác khác nhau có thể chia sẻ **cơ chế kỹ thuật** như định dạng tài liệu hoặc tra cứu thông tin. Nhưng các quyết định nghiệp vụ (khi nào cấp số hóa đơn, khi nào được phát hành, cách xử lý gửi lỗi) cần có nơi sở hữu rõ.

Một mô hình tổng quát:

```mermaid
flowchart TD
    UI["Caller / Use case"] --> A["previewInvoice"]
    UI --> B["issueInvoice"]
    UI --> C["issueAndEmailInvoice"]
    A --> R["Render bản xem trước"]
    B --> S["Phát hành và lưu chứng từ"]
    C --> S
    C --> E["Gửi chứng từ đã phát hành"]
    R -. "Tái sử dụng thành phần thuần khi hợp đồng cho phép" .-> S
```

Sơ đồ là **mô hình khái niệm**. Đường ranh giới giữa render và phát hành phải dựa trên hợp đồng nghiệp vụ thực; không suy ra chỉ từ tên hàm.

## 7. Test nên kiểm tra hành vi và tổ hợp cờ như thế nào?

Khi thay API cờ, điều khó nhất thường không phải cú pháp mà là **giữ đúng số lần gọi, thứ tự tác dụng phụ và trường hợp lỗi**.

### 7.1. Ghi lại “bảng hành vi hiện tại” trước khi sửa

| Lệnh cũ | Phát sinh tài liệu | Lưu vào repository | Gửi mail | API mới tương đương |
| --- | --- | --- | --- | --- |
| `generateInvoice(order, true, false)` | Có | Không | Không | `previewInvoice(order)` |
| `generateInvoice(order, true, true)` | Có | Không | Không | Adapter → `previewInvoice(order)` |
| `generateInvoice(order, false, false)` | Có | Có | Không | `issueInvoice(order)` |
| `generateInvoice(order, false, true)` | Có | Có | Có, **sau khi lưu** | `issueAndEmailInvoice(order)` |

Bảng này chính là **bằng chứng cần đối chiếu bằng test**. Nó tránh việc người viết vô tình “sửa luôn” một hành vi lạ mà không có yêu cầu nghiệp vụ.

### 7.2. Ví dụ test JUnit 5 và Mockito

Đoạn test dưới đây minh họa cách kiểm tra **tác dụng phụ**, giả sử các interface và kiểu dữ liệu trong ví dụ đã được khai báo trong dự án:

```java
import static org.mockito.Mockito.*;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class InvoiceServiceTest {
    @Test
    void previewDoesNotSaveOrEmail() {
        InvoiceRenderer renderer = mock(InvoiceRenderer.class);
        InvoiceRepository repository = mock(InvoiceRepository.class);
        InvoiceMailer mailer = mock(InvoiceMailer.class);
        Order order = mock(Order.class);
        InvoiceDocument document = mock(InvoiceDocument.class);
        when(renderer.render(order)).thenReturn(document);

        InvoiceService service =
            new InvoiceService(renderer, repository, mailer);

        service.previewInvoice(order);

        verify(renderer).render(order);
        verifyNoInteractions(repository, mailer);
    }

    @Test
    void issueAndEmailSavesBeforeSending() {
        InvoiceRenderer renderer = mock(InvoiceRenderer.class);
        InvoiceRepository repository = mock(InvoiceRepository.class);
        InvoiceMailer mailer = mock(InvoiceMailer.class);
        Order order = mock(Order.class);
        InvoiceDocument document = mock(InvoiceDocument.class);
        when(renderer.render(order)).thenReturn(document);
        when(order.customerEmail()).thenReturn("test@example.com");

        InvoiceService service =
            new InvoiceService(renderer, repository, mailer);

        service.issueAndEmailInvoice(order);

        InOrder orderOfCalls = inOrder(repository, mailer);
        orderOfCalls.verify(repository).save(document);
        orderOfCalls.verify(mailer)
            .send("test@example.com", document);
    }
}
```

Hai test chỉ minh họa một phần hợp đồng, **chưa đủ để chứng minh toàn bộ hệ thống đúng**. Trước khi refactor thật, cần xác định và bảo vệ thêm:

- `issueInvoice()` có lưu chính xác một lần và **không gửi mail** không?
- Khi render lỗi, repository và mailer có được gọi không?
- Khi lưu thất bại, có gửi email không? Phiên bản cũ không gửi trong trường hợp này.
- Khi email thất bại sau lúc lưu, hóa đơn có còn được ghi nhận không?
- Khi caller gọi lại do timeout, có phát hành hoặc gửi trùng không? Trường hợp này có thể cần **idempotency** và cơ chế xử lý riêng.
- Adapter cũ có giữ nguyên tổ hợp cờ hiếm gặp không?

Với nghiệp vụ hóa đơn thật, trạng thái pháp lý, số chứng từ, chữ ký điện tử và điều kiện giao dịch có thể đòi hỏi test ở tầng tích hợp hoặc chấp nhận. **Đừng đổi cơ chế giao dịch, retry hay bất đồng bộ trong cùng lần refactor chỉ để bỏ cờ.**

### 7.3. Coverage không thay thế bảng hành vi

Mức bao phủ câu lệnh 100% có thể vẫn bỏ sót **tổ hợp cờ** khiến một nhánh bị vô hiệu hóa, ví dụ `preview=true, sendEmail=true`. Cần kết hợp:

- Bảng các tổ hợp có ý nghĩa và kết quả mong đợi.
- Test cho quyết định nghiệp vụ, tác dụng phụ và thứ tự tương tác.
- Test trường hợp thất bại và các bất biến quan trọng.
- Test đối chiếu trước/sau khi chuyển API.

Không phải mọi tổ hợp phải có một test riêng nếu chúng **tương đương đã được chứng minh**; nhưng phải ghi rõ tổ hợp nào là hợp lệ, không hợp lệ hoặc cùng một hành vi.

## 8. Khi nào chọn cách refactoring khác?

**Tạo phương thức có tên riêng** là lựa chọn tốt khi cờ biểu diễn **các hành động độc lập, có ý nghĩa rõ**. Những bối cảnh khác có thể cần kỹ thuật khác.

| Bối cảnh sau khi kiểm chứng | Kỹ thuật cân nhắc | Điều cần chú ý |
| --- | --- | --- |
| Hai giá trị cờ thực sự chọn hai **hành động công khai** | **Replace Parameter with Explicit Methods** | Tên thể hiện ý định; giữ hành vi cũ khi chuyển caller |
| Cờ chỉ mang **giá trị dữ liệu** như trạng thái bật/tắt | **Giữ Boolean** nếu rõ ràng, hoặc value object khi miền phức tạp | Không cần tạo hai phương thức chỉ vì kiểu Boolean |
| Nhiều tham số **dữ liệu liên quan** luôn đi cùng nhau | **Introduce Parameter Object** | Nhóm một khái niệm thực, kiểm tra bất biến; không chỉ giấu các cờ hành vi |
| Một tham số chọn **một trong vài chế độ hợp lệ** của cùng nghiệp vụ | **Enum** hoặc kiểu đại diện chế độ có tên | Enum cải thiện API nhưng vẫn cần xem hàm có quá nhiều nhánh không |
| Nhiều cách **triển khai cùng hợp đồng** thay đổi/mở rộng độc lập | **Strategy**, polymorphism hoặc các policy riêng | Không tạo class cho từng giá trị chỉ để xóa một `if` đơn giản |
| Cờ quyết định có gọi bước gửi thông báo trong một use case | **Tách phối hợp** thành các thao tác có tên, hoặc orchestrator rõ trách nhiệm | Phân biệt “tạo dữ liệu” và “gây tác dụng phụ” |
| Cờ để bỏ qua validation hoặc authorization | **Điều tra bất biến và quyền truy cập** trước | Không chuyển thành API “unsafe” công khai nếu không có lý do được xác nhận |

### 8.1. Parameter object: giải quyết dữ liệu đi cùng nhau, không che cờ

Một đề xuất chưa chắc cải thiện thiết kế:

```java
record InvoiceOptions(
    boolean preview,
    boolean save,
    boolean sendEmail,
    boolean retry
) {}

generateInvoice(order, options);
```

Số tham số trực tiếp giảm từ năm xuống hai, nhưng **bốn công tắc vẫn chọn nhiều quy trình** và có thể cho phép các tổ hợp vô nghĩa.

Parameter object hữu ích hơn khi đóng gói **dữ liệu có liên quan**, ví dụ thông tin xuất hóa đơn `InvoiceRecipient` gồm tên, địa chỉ, mã số thuế. Nếu thực sự cần mô hình hóa các chế độ, dùng một kiểu chỉ biểu diễn **những trạng thái hợp lệ** có thể tốt hơn nhiều Boolean độc lập.

### 8.2. Enum: tăng độ rõ nhưng chưa chắc tách trách nhiệm

```java
enum InvoiceAction {
    PREVIEW,
    ISSUE,
    ISSUE_AND_EMAIL
}

generateInvoice(order, InvoiceAction.ISSUE_AND_EMAIL);
```

Lời gọi trên rõ hơn `generateInvoice(order, false, true)` và không biểu diễn tổ hợp cờ `true, true` vô nghĩa. Tuy nhiên, bên trong `generateInvoice()` vẫn có thể là một hàm dài với ba nhánh lớn. Nếu mỗi nhánh có lý do thay đổi và phụ thuộc riêng, **tạo phương thức có tên riêng** hoặc phân chia orchestration theo use case có thể tốt hơn.

Enum là lựa chọn hợp lý khi **mode là một khái niệm miền thực** và các mode cùng tham gia một hợp đồng ổn định; không có kỹ thuật duy nhất đúng cho mọi trường hợp.

### 8.3. Strategy: cho những biến thể thuật toán thực sự độc lập

Ví dụ phương thức `calculatePrice(order, boolean isWholesale)` chọn hai chính sách có cách tính, điều kiện, lịch sử thay đổi và chủ sở hữu khác nhau. Khi chính sách tiếp tục tăng, có thể dùng:

```java
interface PricingPolicy {
    Money priceFor(Order order);
}

Money calculatePrice(Order order, PricingPolicy policy) {
    return policy.priceFor(order);
}
```

Ở đây, `PricingPolicy` có ý nghĩa nếu các biến thể thực sự có vòng đời riêng và việc truyền chính sách qua ranh giới kiến trúc là hợp lý. Nếu hệ thống chỉ có một nhánh `if` ổn định, tạo một hệ phân cấp lớp chỉ vì một cờ có thể là **overengineering**.

## 9. Kiểm chứng bằng mã, test, lịch sử thay đổi và chỉ số

Trước khi chọn refactor, hãy viết giả thuyết có thể kiểm chứng:

> “Phương thức `generateInvoice()` có hai cờ chọn ba hành vi và một tổ hợp bị bỏ qua. Điều này khiến caller khó hiểu ý định và mỗi thay đổi ở phát hành hoặc gửi mail cùng đụng một phương thức. Tôi sẽ kiểm tra toàn bộ caller, test bốn tổ hợp, hậu quả khi lỗi và các lần sửa liên quan.”

### 9.1. Bằng chứng từ mã nguồn

Tìm các thông tin:

1. Danh sách nơi gọi và **giá trị cờ thực sự truyền vào**.
2. Biểu đồ `if/else` hoặc `switch` dựa trên cờ; vùng nào phụ thuộc từng cờ.
3. Các **tác dụng phụ**: lưu, xóa, gửi HTTP/email, ghi sự kiện, thao tác transaction.
4. Các tổ hợp có hành vi giống nhau hoặc mâu thuẫn.
5. Cờ nào chỉ mang dữ liệu, cờ nào chuyển **mục đích hành động**.
6. Lớp nào có trách nhiệm chính đối với chính sách đang nằm trong nhánh cờ.

Trong một repository thông thường, có thể dùng tìm kiếm văn bản hoặc “Find Usages” từ IDE để tìm khai báo và caller. Chỉ tìm chuỗi `boolean` là chưa đủ: tham số có thể dùng enum, `int mode`, `String action`, hoặc điều kiện được chuyển xuống helper.

### 9.2. Bằng chứng từ test

Lập bảng đầu vào/hành vi rồi xác nhận:

- Nhánh được chạy và kết quả trả về.
- Tác dụng phụ nào phải xảy ra, tác dụng phụ nào bị cấm.
- Thứ tự các tương tác quan trọng.
- Trường hợp lỗi và retry.
- Tổ hợp biên và tương tác giữa các cờ.

Một test “hàm trả tài liệu” không đủ để khẳng định việc **không lưu** hoặc **không gửi email**. Các hành vi phủ định cần assertion hoặc kiểm chứng thích hợp.

### 9.3. Bằng chứng từ lịch sử thay đổi

Quan sát các commit/pull request liên quan:

- Các lần đổi quy tắc **xem trước** có chạm cùng vùng với **phát hành** không?
- Thay đổi kênh gửi email có buộc sửa một phương thức tính/tạo chứng từ không?
- Có bug do truyền nhầm `true/false`, tổ hợp cờ khó hiểu hoặc quên cập nhật nhánh không?
- Những lần thêm tính năng có dẫn tới việc thêm `boolean enableX` liên tiếp không?

Lịch sử giúp nhìn ra **những lý do thay đổi**; không nên đồng nhất việc nhiều file cùng đổi với Shotgun Surgery nếu đó chỉ là cập nhật API, test và giao diện hợp lệ.

### 9.4. Chỉ số để định vị, không để kết luận máy móc

| Bằng chứng hoặc chỉ số | Gợi ý điều gì? | Giới hạn |
| --- | --- | --- |
| **Số tham số Boolean/mode** | API có thể khó hiểu, đặc biệt khi nhiều cờ cùng kiểu | Một Boolean dữ liệu có thể hoàn toàn hợp lý |
| **Số tổ hợp lý thuyết `2^n`** | Các kết hợp cần được giải thích hoặc giới hạn | Không đồng nghĩa số đường thực thi hay số test tối thiểu |
| **Cyclomatic/cognitive complexity** | Nhánh và mức lồng có thể khiến người đọc khó theo dõi | Thuật toán nhất quán vẫn có thể nhiều nhánh |
| **LOC phương thức** | Cảnh báo Long Method khi các nhánh lớn dần | Không trực tiếp đo số trách nhiệm |
| **Fan-out/phụ thuộc** | Một hàm có thể biết quá nhiều hệ thống ngoài | Orchestrator hợp lệ cũng có thể gọi nhiều service |
| **Test coverage** | Xác định mã nào được thực thi bởi test | Không chứng minh đã kiểm tra mọi tổ hợp hoặc tác dụng phụ |
| **Tần suất thay đổi/bug hồi quy** | Ước lượng rủi ro bảo trì thực tế | Phụ thuộc dữ liệu và lý do commit |

**Không có ngưỡng phổ quát** như “cứ có hai Boolean là phải tách hàm”. Hãy ưu tiên những cờ tạo **hành vi khác biệt có tác dụng phụ, quy tắc độc lập hoặc tổ hợp không rõ nghĩa**.

## 10. Liên hệ với các code smell khác

Một cờ có thể là **điểm khởi đầu** dẫn đến các smell lớn hơn, nhưng cần phân biệt các triệu chứng.

| Smell | Mối liên hệ có thể gặp với cờ điều khiển |
| --- | --- |
| **Long Parameter List** | Nhiều cờ và dữ liệu đi cùng nhau làm lời gọi dài, dễ truyền sai vị trí, nhiều trạng thái không hợp lệ |
| **Long Method** | Mỗi cờ thêm một nhánh lớn, khiến hàm vừa điều phối vừa cài đặt nhiều hành vi |
| **Large Class** | Lớp sở hữu toàn bộ các mode và các nhánh không liên quan, đổi vì nhiều lý do |
| **Duplicate Code** | Hai nhánh khác mode lặp những bước hoặc quyết định nghiệp vụ; cần xác nhận cùng lý do thay đổi trước khi gộp |
| **Feature Envy** | Một nhánh phải truy cập nhiều dữ liệu của đối tượng khác để ra quyết định vốn thuộc đối tượng đó |
| **Shotgun Surgery** | Một thay đổi chính sách buộc cập nhật nhiều nhánh cờ hoặc nhiều nơi gọi truyền tổ hợp khác nhau |

Ví dụ, `generateInvoice(order, preview, sendEmail)` chưa chắc là Long Method nếu thân hàm ngắn, nhưng **các hành vi xem trước, phát hành và gửi** vẫn có thể cần hợp đồng khác nhau. Ngược lại, việc tách thành ba phương thức không tự giải quyết vấn đề nếu cùng một quy tắc đang bị sao chép bên trong chúng.

## 11. Quy trình quyết định refactoring an toàn

Có thể dùng quy trình sáu bước:

1. **Đặt tên ý định của caller.** Cờ đang thể hiện hành động gì: xem trước, phát hành, gửi, xác nhận, bỏ qua hay bật một thuộc tính?
2. **Vẽ bảng tổ hợp cờ.** Xác định hành vi, kết quả và tác dụng phụ cho từng tổ hợp có thể xuất hiện.
3. **Tìm lý do thay đổi và nơi sở hữu.** Các nhánh thực sự là cùng một nghiệp vụ với dữ liệu khác nhau hay nhiều hành động độc lập?
4. **Bảo vệ hợp đồng bằng test.** Kiểm tra nhánh, kết quả, lỗi, thứ tự tác dụng phụ và cả những tổ hợp bị bỏ qua.
5. **Chọn refactoring nhỏ nhất giải quyết nguyên nhân.** Phương thức có tên riêng cho hành động khác nhau; parameter object cho dữ liệu gắn kết; enum cho mode nghiệp vụ; strategy cho biến thể có hợp đồng riêng.
6. **Chuyển caller, kiểm chứng và đánh giá lại.** Giữ adapter khi cần tương thích; loại bỏ nhánh cũ chỉ sau khi đã xác minh các nơi sử dụng và hành vi.

**Refactoring** về nguyên tắc giữ nguyên hành vi bên ngoài. Việc chuyển từ “bỏ qua `sendEmail=true` trong preview” sang “ném lỗi khi kết hợp hai cờ” là **thay đổi hợp đồng**, cần quyết định riêng. Không nên lén thay đổi dưới danh nghĩa “dọn code”.

### Checklist trước khi dừng

- Caller có thể đọc và hiểu ý định **mà không phải nhớ vị trí các cờ**?
- Mọi hành động hợp lệ đã có cách gọi rõ; tổ hợp không hợp lệ được xử lý có chủ đích?
- Chính sách nghiệp vụ và tác dụng phụ có **nơi sở hữu rõ**?
- Test bảo vệ kết quả, trường hợp lỗi và các tác dụng phụ quan trọng?
- Một thay đổi điển hình có còn phải sửa nhiều nhánh không liên quan?
- Việc tách tiếp có lợi ích thực tế, hay chỉ tăng số helper/class?
- Nếu còn API cũ, đã có kế hoạch tương thích và test cho hành vi cũ?

Có thể **dừng** khi các hành động và trách nhiệm đã rõ, hành vi được bảo vệ, việc thay đổi có phạm vi xác định và tách thêm không mang lại lợi ích xứng đáng.

## 12. Các ngộ nhận cần tránh

1. **“Hễ thấy Boolean parameter là smell.”** Trạng thái `setActive(boolean)` là dữ liệu có ý nghĩa và có thể rất tự nhiên.
2. **“Đổi Boolean thành enum là đã chữa xong.”** Enum có tên rõ hơn, nhưng nhiều nhánh và trách nhiệm vẫn có thể tồn tại.
3. **“Cho mọi cờ vào options object là đủ.”** Parameter object có thể chỉ che giấu hàng loạt tổ hợp vô nghĩa.
4. **“Hàm có hai cờ chắc chắn phải có bốn test.”** Có bốn tổ hợp đầu vào lý thuyết, nhưng test cần dựa trên hợp đồng, tính tương đương và rủi ro của từng tổ hợp.
5. **“Tách mỗi nhánh thành một lớp Strategy là tốt nhất.”** Nếu chỉ có hai biến thể ổn định, framework đa hình có thể làm code phức tạp hơn.
6. **“Có phương thức công khai mới thì xóa ngay API cũ.”** Caller ngoài hệ thống hoặc các luồng hiếm gặp có thể vẫn dựa vào tổ hợp cờ cũ.
7. **“Refactor là dịp đổi luôn hành vi lạ.”** Thay lỗi hợp đồng/ nghiệp vụ nên được xác định và test riêng.
8. **“Tất cả side effect có thể hoán đổi thứ tự.”** Gửi trước khi lưu, lưu sau khi gửi hoặc retry thiếu idempotency có thể gây lỗi nghiêm trọng.
9. **“Code ngắn là đủ an toàn.”** Một hàm ngắn nhưng cho phép bỏ qua kiểm tra quyền hoặc gửi chứng từ chưa phát hành vẫn có rủi ro.
10. **“Công cụ báo complexity cao là đủ kết luận.”** Cần đọc caller, phụ thuộc, chính sách và lịch sử để kiểm chứng.

## 13. Bài tập phân tích

### Tình huống A — Chọn hành động bằng cờ

```java
void publishArticle(Article article, boolean notifyFollowers) {
    repository.publish(article);
    if (notifyFollowers) {
        notificationService.notifyFollowers(article);
    }
}
```

Hãy phân tích:

1. `notifyFollowers` là tùy chọn của **cùng hành động phát hành** hay biểu diễn **hai use case**?
2. Nếu thông báo thất bại sau khi bài đã được xuất bản, hệ thống phải làm gì?
3. Lời gọi `publishArticle(article, true)` có đủ dễ đọc trong dự án này không?
4. Khi nào bạn chọn `publishAndNotify()`, khi nào bạn giữ cờ, và test nào bảo vệ quyết định?

**Gợi ý:** không có đáp án chỉ dựa vào cú pháp. Nếu gửi thông báo là một hành động có quyền truy cập, retry và vòng đời riêng, tách có thể hữu ích. Nếu đây chỉ là một lựa chọn ổn định của use case phát hành, giữ một API có tên rõ cũng có thể hợp lý.

### Tình huống B — Cờ có thể vi phạm bất biến

```java
void transferMoney(
        Account from,
        Account to,
        Money amount,
        boolean skipFraudCheck
) {
    // ...
}
```

Hãy đặt câu hỏi:

1. Ai có quyền bỏ qua kiểm tra gian lận, trong điều kiện nào?
2. Cờ này đang thể hiện một **trạng thái dữ liệu** hay một **quyền thực thi quy trình khác**?
3. Có cần tách use case đặc quyền, kiểm tra phân quyền và audit không?
4. Test nào chứng minh nhánh bỏ qua không thể bị gọi trái phép?

**Gợi ý:** refactoring về cấu trúc không tự bảo đảm an toàn nghiệp vụ. Cần xác nhận hợp đồng quyền và kiểm soát thực tế; không mặc định tạo một phương thức `transferWithoutChecks()` công khai.

### Tình huống C — Boolean dữ liệu

```java
void setMarketingConsent(Customer customer, boolean consent) {
    customer.setMarketingConsent(consent);
    repository.save(customer);
}
```

Hãy phân biệt vì sao `consent` là **giá trị cần lưu** và có thể hợp lý, trong khi `skipValidation` hoặc `sendEmail` thường biểu thị **chế độ thực hiện**. Nếu luật về đồng ý nhận quảng cáo yêu cầu ghi thời điểm, nguồn và phiên bản văn bản chấp thuận, bạn sẽ cân nhắc một **value object** nào thay vì Boolean đơn lẻ?

### Bài tập tổng hợp

Cho phương thức:

```java
Result process(
        Document document,
        boolean draft,
        boolean persist,
        boolean notify,
        boolean urgent
) {
    // Nhiều nhánh chọn quy trình và tác dụng phụ.
    return null; // Mã minh họa.
}
```

Hãy lập **bảng tổ hợp có ý nghĩa** (bốn Boolean có tối đa 16 tổ hợp), chỉ ra các tổ hợp không hợp lệ, gom các hành động nghiệp vụ thực sự khác nhau và đề xuất API mới. Nêu rõ:

- Cờ nào là **dữ liệu** và cờ nào là **lệnh điều khiển**?
- Ai sở hữu từng quy tắc, và các bước nào có tác dụng phụ?
- Test nào bắt lỗi đảo cờ hoặc bỏ sót tổ hợp?
- Bạn sẽ chuyển đổi caller thế nào để giữ hành vi và không tạo thêm trách nhiệm sai?

## Ghi nhớ

**Một tham số cờ đáng nghi khi nó buộc một hàm phải hiểu và thực hiện nhiều hành động có ý nghĩa khác nhau.** Tìm dấu hiệu ở **tên lời gọi, nhánh điều kiện, tổ hợp cờ, tác dụng phụ và lý do thay đổi**, rồi kiểm chứng bằng caller, test, lịch sử và chỉ số. Không phải mọi Boolean đều là smell. Chỉ refactor khi việc đặt tên hành động, phân chia trách nhiệm hoặc mô hình hóa dữ liệu thực sự giúp mã **dễ đọc, dễ kiểm thử và dễ thay đổi** hơn.
