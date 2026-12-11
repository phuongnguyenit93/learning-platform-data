# Chuyển đổi từng bước và giữ hành vi quan sát được

## Mục tiêu

Tái cấu trúc (refactoring) là thay đổi cấu trúc bên trong của phần mềm để mã dễ hiểu, dễ kiểm thử và dễ thay đổi hơn, trong khi hành vi mà người sử dụng hoặc hệ thống phụ thuộc vào vẫn được giữ nguyên. Với thiết kế liên kết lỏng, mục tiêu thường là làm rõ ranh giới giữa các thành phần, đóng gói chi tiết triển khai, đảo ngược phụ thuộc và đưa các phụ thuộc bên ngoài vào từ nơi khởi tạo ứng dụng.

Một lần tái cấu trúc an toàn thường gồm nhiều thay đổi nhỏ. Sau mỗi thay đổi, ta có thể kiểm tra hệ thống vẫn đáp ứng cùng một hợp đồng. Cách làm này giảm phạm vi cần điều tra khi có lỗi và tránh biến một công việc cải thiện cấu trúc thành một lần viết lại khó kiểm soát.

Sau bài học, người học có thể:

- Phân biệt thay đổi cấu trúc với thay đổi chức năng.
- Xác định hành vi quan sát được cần giữ lại trước khi sửa mã.
- Tạo kiểm thử đặc tả hành vi hiện tại khi tài liệu hoặc kiểm thử còn thiếu.
- Tách chi tiết triển khai khỏi logic nghiệp vụ bằng encapsulation và một ranh giới cộng tác rõ ràng.
- Áp dụng Dependency Inversion và dependency injection theo từng bước.
- Kiểm tra hợp đồng ở ranh giới thành phần sau khi thay đổi.

## 1. Hành vi quan sát được là gì?

Hành vi quan sát được là mọi kết quả mà một thành phần bên ngoài có thể dựa vào. Nó rộng hơn giá trị trả về của một hàm. Tùy loại hệ thống, hợp đồng hiện tại có thể bao gồm:

- Đầu vào được chấp nhận, giá trị trả về và định dạng dữ liệu.
- Ngoại lệ, mã lỗi, thông báo lỗi hoặc mã trạng thái.
- Thay đổi được ghi vào cơ sở dữ liệu, tệp hoặc bộ nhớ dùng chung.
- Sự kiện, thông báo hoặc lời gọi đến dịch vụ bên ngoài.
- Thứ tự các tác động phụ khi thứ tự đó ảnh hưởng đến kết quả.
- Quy tắc retry, timeout, idempotency và các cam kết thời gian mà bên gọi có thể nhận thấy.

Ví dụ, một hàm có thể trả về trạng thái **issued** sau khi đánh dấu hóa đơn đã phát hành và gửi email. Nếu việc gửi email thất bại, trạng thái hóa đơn vẫn có thể đã được cập nhật. Đây cũng là hành vi hiện tại cần được ghi nhận. Có thể sau này nhóm muốn thay đổi quy tắc này, nhưng quyết định nghiệp vụ đó nên được thực hiện và đánh giá riêng.

Không phải mọi chi tiết nội bộ đều là hợp đồng. Tên biến cục bộ, thứ tự gọi hai hàm thuần không có tác động phụ, hoặc việc dùng một lớp trợ giúp cụ thể thường không phải điều người gọi cần dựa vào. Kiểm thử nên tập trung vào điều có ý nghĩa ở ranh giới, thay vì cố định mọi dòng mã nội bộ.

## 2. Nguyên tắc khi refactor

**Giữ phạm vi thay đổi nhỏ.** Mỗi bước nên có một mục đích dễ diễn đạt, chẳng hạn “đưa việc tạo SMTP client ra khỏi logic phát hành hóa đơn”. Tránh gộp đổi cấu trúc, sửa lỗi và thêm tính năng vào cùng một thay đổi. Khi cần thay đổi chức năng, hãy mô tả rõ hành vi mới và kiểm thử nó như một yêu cầu riêng.

**Đo được trạng thái ban đầu.** Chạy bộ kiểm thử hiện có, ghi nhận các trường hợp quan trọng và bổ sung kiểm thử đặc tả hành vi trước khi thay đổi. Nếu kiểm thử hiện có không bao phủ một ranh giới quan trọng, hãy bổ sung phần còn thiếu trước khi chỉnh cấu trúc.

**Tạo một bước chuyển tiếp có thể kiểm chứng.** Khi một thành phần đang tự tạo phụ thuộc cụ thể, có thể trước hết đóng gói thao tác tạo đó vào một phương thức hoặc factory. Sau đó giới thiệu hợp đồng, cho phép truyền phụ thuộc từ bên ngoài, chuyển nơi khởi tạo và cuối cùng loại bỏ đường chuyển tiếp.

**Giữ hợp đồng nhỏ và có ý nghĩa.** Một abstraction tốt thể hiện điều thành phần cần làm, không phơi bày toàn bộ API của thư viện bên thứ ba. Không cần tạo interface cho mọi lớp. Ưu tiên các ranh giới có khả năng thay đổi độc lập, như cơ sở dữ liệu, hệ thống gửi thư, thanh toán, lưu trữ hoặc dịch vụ từ xa.

**Kiểm thử đúng ranh giới.** Kiểm thử đơn vị của logic nghiệp vụ có thể dùng fake hoặc stub để thay thế dịch vụ bên ngoài. Adapter kết nối dịch vụ thật cần có kiểm thử hợp đồng hoặc tích hợp riêng để xác minh cách chuyển đổi dữ liệu, lỗi và cấu hình.

## 3. Quy trình chuyển đổi từng bước

### Bước 1: Khảo sát và chụp lại trạng thái hiện tại

Trước khi sửa, đọc thành phần cần thay đổi cùng các nơi gọi nó. Xác định:

1. Ai gọi thành phần và họ sử dụng kết quả nào?
2. Thành phần đọc hoặc ghi dữ liệu ở đâu?
3. Nó tạo ra tác động phụ nào và theo thứ tự nào?
4. Những lỗi nào có thể truyền ra ngoài?
5. Có kiểm thử nào đang bảo vệ các trường hợp đó?

Chạy kiểm thử liên quan và ghi nhận kết quả. Nếu có thể, chạy thêm kiểm thử tích hợp cho những ranh giới mà fake không thể mô phỏng đầy đủ, chẳng hạn giao thức của nhà cung cấp hoặc schema dữ liệu.

### Bước 2: Viết characterization tests

Characterization test là kiểm thử ghi lại điều chương trình hiện tại thực sự làm. Nó hữu ích khi mã cũ thiếu tài liệu, có hành vi lịch sử khó đoán hoặc chưa có đủ kiểm thử. Trước hết, hãy mô tả đầu vào, kết quả, tác động phụ và lỗi của các luồng quan trọng.

Với ví dụ phát hành hóa đơn, các trường hợp đáng ghi nhận gồm:

- Hóa đơn tồn tại: trả về đúng cấu trúc kết quả, đánh dấu hóa đơn và gửi đúng nội dung email.
- Hóa đơn không tồn tại: phát sinh đúng loại lỗi và không ghi trạng thái hay gửi email.
- Dịch vụ email gặp lỗi: lỗi được truyền ra như hiện tại; đồng thời xác nhận trạng thái hóa đơn có bị cập nhật trước đó hay không.

Kiểm thử ban đầu đôi khi cần mock một lớp cụ thể hoặc thay factory để chặn kết nối mạng. Đây có thể là cầu nối tạm thời. Khi đã có điểm tiêm phụ thuộc, hãy chuyển kiểm thử sang dùng hợp đồng cộng tác và bỏ các khẳng định chỉ liên quan đến cách tạo đối tượng nội bộ.

Không suy diễn rằng hành vi hiện tại là hành vi tốt nhất. Mục đích của characterization test là ghi nhận chính xác hiện trạng để việc refactor không vô tình thay đổi nó. Nếu phát hiện một lỗi nghiệp vụ, hãy ghi nhận và thống nhất cách sửa riêng.

### Bước 3: Tách chi tiết triển khai bằng encapsulation

Giả sử lớp nghiệp vụ tự tạo SMTP client ngay trong phương thức:

~~~python
class InvoiceService:
    def __init__(self, repository):
        self.repository = repository

    def issue(self, invoice_id):
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Không tìm thấy hóa đơn: {invoice_id}")

        self.repository.mark_issued(invoice_id)

        mailer = SmtpMailer(host="smtp.internal")
        mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

**InvoiceService** đang chịu trách nhiệm cho cả quy tắc phát hành hóa đơn lẫn cách khởi tạo một thư viện gửi email. Việc tạo SMTP client nằm sâu trong phương thức khiến kiểm thử khó thay thế dịch vụ email và khiến thay đổi nhà cung cấp có thể lan vào logic nghiệp vụ.

Một bước nhỏ là gom việc khởi tạo vào một phương thức riêng:

~~~python
class InvoiceService:
    # Các phần khác của lớp được giữ nguyên.
    def _new_mailer(self):
        return SmtpMailer(host="smtp.internal")

    def issue(self, invoice_id):
        # Kiểm tra và cập nhật hóa đơn như trước.
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Không tìm thấy hóa đơn: {invoice_id}")

        self.repository.mark_issued(invoice_id)
        self._new_mailer().send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

Đây là một seam (điểm thay thế) có thể được ghi đè trong kiểm thử hoặc được dùng ở bước chuyển tiếp tiếp theo. Hành vi mặc định vẫn tạo cùng SMTP client với cùng cấu hình. Chạy lại characterization tests để xác nhận kết quả và thứ tự tác động phụ không đổi.

Encapsulation có ích khi nó che giấu quyết định triển khai sau một điểm truy cập ổn định. Chỉ chuyển vài dòng vào một phương thức không tự động tạo ra thiết kế tốt; giá trị xuất hiện khi thành phần bên ngoài không còn phải biết chi tiết tạo và sử dụng đối tượng cụ thể đó.

### Bước 4: Định nghĩa hợp đồng cộng tác

Dependency Inversion Principle (DIP) nói rằng thành phần cấp cao chứa chính sách nghiệp vụ không nên phụ thuộc trực tiếp vào chi tiết cấp thấp. Cả hai nên phụ thuộc vào abstraction phù hợp. Abstraction nên mô tả điều thành phần nghiệp vụ cần, thay vì sao chép nguyên xi API của một thư viện.

Trong Python có thể biểu đạt hợp đồng bằng **Protocol**:

~~~python
from typing import Protocol

class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        ...
~~~

**InvoiceService** chỉ cần khả năng gửi một thông điệp với người nhận, tiêu đề và nội dung. Nó không cần biết SMTP host, cách mở socket hay thư viện cụ thể nào thực hiện việc gửi. **SmtpMailer** có thể đáp ứng hợp đồng này. Nếu thư viện bên thứ ba có API khác, hãy viết một adapter chuyển đổi từ hợp đồng nội bộ sang API đó.

Hợp đồng cần đủ nhỏ để bên gọi dễ hiểu và đủ rõ để triển khai khác nhau có thể tuân thủ. Tránh đưa các kiểu dữ liệu hoặc ngoại lệ riêng của nhà cung cấp xuyên qua ranh giới nếu nghiệp vụ không cần chúng.

### Bước 5: Đưa phụ thuộc vào từ bên ngoài (dependency injection)

Dependency injection (DI) là kỹ thuật cung cấp một phụ thuộc cho thành phần từ bên ngoài, thay vì để thành phần tự tạo phụ thuộc đó. Sau khi có hợp đồng, ta có thể bổ sung tham số cho constructor. Trong giai đoạn chuyển tiếp, tham số có thể là tùy chọn để các nơi gọi cũ tiếp tục hoạt động:

~~~python
class InvoiceService:
    def __init__(self, repository, mailer=None):
        self.repository = repository
        self._mailer = mailer

    def _new_mailer(self):
        return SmtpMailer(host="smtp.internal")

    def issue(self, invoice_id):
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Không tìm thấy hóa đơn: {invoice_id}")

        self.repository.mark_issued(invoice_id)
        mailer = (
            self._mailer
            if self._mailer is not None
            else self._new_mailer()
        )
        mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

Kiểm tra **is not None** rõ ràng hơn dùng **or**: một đối tượng phụ thuộc có thể có quy tắc truthiness riêng. Với cách chuyển tiếp này, lời gọi **InvoiceService(repository)** vẫn dùng SMTP như trước, còn kiểm thử có thể truyền **RecordingMailer** vào. Chạy lại các kiểm thử cũ và thêm kiểm thử qua phụ thuộc được tiêm.

Sau đó, chuyển nơi tạo **InvoiceService** sang truyền một implementation rõ ràng. Khi đã tìm và cập nhật tất cả nơi gọi, có thể bỏ factory mặc định và yêu cầu **mailer** trong constructor. Việc chuyển từ tham số tùy chọn sang bắt buộc làm thay đổi API khởi tạo, vì vậy cần tìm toàn bộ call site, cập nhật chúng cùng một đợt có kiểm soát và chạy kiểm thử phù hợp.

### Bước 6: Đặt việc kết nối implementation ở composition root

Composition root là nơi ứng dụng lắp ghép các thành phần cụ thể, thường ở điểm khởi động hoặc cấu hình ứng dụng. Đây là nơi phù hợp để biết ứng dụng đang dùng SMTP, cơ sở dữ liệu hay nhà cung cấp nào.

~~~python
def build_invoice_service(repository):
    mailer = SmtpMailer(host="smtp.internal")
    return InvoiceService(repository, mailer)
~~~

Sau khi hoàn tất chuyển đổi, lớp nghiệp vụ chỉ nhận hợp đồng:

~~~python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class Invoice:
    id: str
    customer_email: str

class InvoiceRepository(Protocol):
    def get(self, invoice_id: str) -> Invoice | None:
        ...

    def mark_issued(self, invoice_id: str) -> None:
        ...

class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        ...

class InvoiceService:
    def __init__(
        self,
        repository: InvoiceRepository,
        mailer: Mailer,
    ):
        self._repository = repository
        self._mailer = mailer

    def issue(self, invoice_id: str) -> dict:
        invoice = self._repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Không tìm thấy hóa đơn: {invoice_id}")

        self._repository.mark_issued(invoice_id)
        self._mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

Trong phiên bản này, **InvoiceService** phụ thuộc vào hai hợp đồng mà nó cần: repository và mailer. Cấu hình SMTP được giữ trong implementation và composition root. Có thể thay **SmtpMailer** bằng một mailer khác hoặc fake trong kiểm thử mà không phải sửa logic phát hành hóa đơn.

### Bước 7: Kiểm thử lại hợp đồng và ranh giới

Kiểm thử đơn vị cho **InvoiceService** nên dùng fake có hành vi xác định. Ví dụ dưới đây giả định **FakeInvoiceRepository** lưu lại các lần cập nhật và **RecordingMailer** lưu lại các thông điệp đã nhận:

~~~python
def test_issue_preserves_result_and_side_effect_order():
    events = []
    invoice = Invoice(
        id="INV-7",
        customer_email="buyer@example.test",
    )
    repository = FakeInvoiceRepository(invoice, events)
    mailer = RecordingMailer(events)

    result = InvoiceService(repository, mailer).issue("INV-7")

    assert result == {"invoice_id": "INV-7", "status": "issued"}
    assert repository.marked == ["INV-7"]
    assert mailer.sent == [
        (
            "buyer@example.test",
            "Invoice issued",
            "Invoice INV-7 has been issued.",
        )
    ]
    assert events == ["marked:INV-7", "sent:INV-7"]
~~~

Kiểm thử lỗi cũng quan trọng. Nếu trước khi refactor, hệ thống đánh dấu hóa đơn trước rồi mới gửi email và truyền nguyên lỗi gửi email ra ngoài, kiểm thử phải giữ được hợp đồng đó:

~~~python
def test_mailer_failure_keeps_existing_failure_behavior():
    repository = FakeInvoiceRepository(
        Invoice("INV-7", "buyer@example.test")
    )
    mailer = FailingMailer(ConnectionError("SMTP unavailable"))
    service = InvoiceService(repository, mailer)

    with pytest.raises(ConnectionError, match="SMTP unavailable"):
        service.issue("INV-7")

    # Giữ thứ tự tác động phụ đã được xác nhận ở phiên bản cũ.
    assert repository.marked == ["INV-7"]
~~~

Với hóa đơn không tồn tại, kiểm thử cần xác nhận **LookupError** được giữ nguyên và mailer không nhận thông điệp nào. Những kiểm thử này bảo vệ hợp đồng ở cấp nghiệp vụ; chúng không cần biết service đã gọi phương thức trợ giúp nào.

Cuối cùng, kiểm thử adapter **SmtpMailer** riêng. Kiểm thử đó xác nhận adapter chuyển đúng người nhận, tiêu đề, nội dung, cấu hình và cách xử lý lỗi của thư viện SMTP. Khi có thể, dùng fake client hoặc máy chủ kiểm thử. Kiểm thử tích hợp với nhà cung cấp thật nên được giới hạn ở môi trường và dữ liệu được kiểm soát.

## 4. Các điểm cần quan sát trong từng lần chuyển đổi

| Giai đoạn | Thay đổi cấu trúc | Bằng chứng cần có |
|---|---|---|
| Trước refactor | Ghi nhận hiện trạng | Bộ kiểm thử nền và characterization tests đạt |
| Tạo seam | Đóng gói khởi tạo phụ thuộc | Hành vi mặc định và cấu hình không đổi |
| Định nghĩa hợp đồng | Thêm abstraction hẹp | Implementation hiện tại đáp ứng hợp đồng |
| Tiêm phụ thuộc | Nhận implementation từ constructor | Fake thay thế được implementation thật trong kiểm thử |
| Chuyển composition root | Tập trung khởi tạo implementation | Các call site được cập nhật và ứng dụng khởi động được |
| Hoàn tất | Bỏ đường chuyển tiếp | Không còn nơi gọi dùng constructor cũ; toàn bộ kiểm thử liên quan đạt |

Ở mỗi giai đoạn, hãy xem xét cả kết quả thành công và đường lỗi. Một thay đổi nhỏ vẫn có thể làm đổi hành vi nếu nó chuyển thứ tự ghi dữ liệu, thay loại ngoại lệ, đổi giá trị mặc định hoặc vô tình gửi thông điệp hai lần.

Với hệ thống lớn, nhiều nơi cùng dùng một implementation hoặc cần thay nhà cung cấp theo từng phần, có thể áp dụng Branch by Abstraction. Trước hết tạo một abstraction ổn định, sau đó chuyển từng nhóm call site sang abstraction đó. Trong thời gian chuyển đổi, các implementation cũ và mới có thể cùng tồn tại sau cùng một hợp đồng. Chỉ gỡ implementation cũ khi đã xác nhận không còn luồng sử dụng.

## 5. Sai lầm thường gặp

**Thay đổi hành vi trong lúc refactor.** Ví dụ chuyển việc gửi email lên trước thao tác cập nhật cơ sở dữ liệu vì cho rằng thứ tự mới hợp lý hơn. Điều đó có thể làm thay đổi trạng thái khi email lỗi. Hãy giữ nguyên thứ tự trước, rồi đề xuất thay đổi nghiệp vụ bằng một yêu cầu riêng.

**Tạo abstraction quá sớm hoặc quá rộng.** Một interface có hàng chục phương thức chỉ phản chiếu thư viện cụ thể có thể làm tăng số lớp mà không giảm phụ thuộc. Bắt đầu từ nhu cầu thật của thành phần gọi và chỉ trừu tượng hóa ranh giới có lý do thay đổi độc lập.

**Dùng mock cho mọi thứ.** Mock chi tiết nội bộ khiến kiểm thử dễ hỏng khi đổi cấu trúc, ngay cả khi hợp đồng bên ngoài không đổi. Ưu tiên fake nhỏ có hành vi rõ ràng cho kiểm thử nghiệp vụ; kiểm thử adapter ở ranh giới tích hợp.

**Chỉ kiểm thử luồng thành công.** Lỗi mạng, dữ liệu thiếu, timeout và tác động phụ dở dang thường bộc lộ những khác biệt quan trọng nhất. Hãy ghi nhận các đường lỗi đang được bên gọi quan sát.

**Giữ mã chuyển tiếp vô thời hạn.** Tham số tùy chọn và factory mặc định hữu ích trong quá trình di chuyển. Nếu không có bước kiểm tra call site và kế hoạch loại bỏ, chúng có thể trở thành hai cách cấu hình tồn tại lâu dài và gây nhầm lẫn.

**Gộp refactor với sửa lỗi.** Nếu vừa đổi ranh giới vừa đổi cách xử lý lỗi, khi kiểm thử thất bại sẽ khó xác định nguyên nhân. Tách thay đổi, nêu rõ hợp đồng cũ và hợp đồng mới, rồi kiểm thử từng mục tiêu.

## 6. Tiêu chí hoàn thành

Một lần refactor có thể được xem là hoàn thành về mặt kỹ thuật khi:

- Các hành vi quan sát được đã được xác định và có kiểm thử phù hợp.
- Logic nghiệp vụ không còn tự phụ thuộc vào chi tiết triển khai cần thay thế.
- Hợp đồng cộng tác rõ ràng, hẹp và thuộc về nhu cầu của thành phần gọi.
- Dependency được cung cấp tại ranh giới khởi tạo phù hợp.
- Adapter chịu trách nhiệm chuyển đổi giữa hợp đồng nội bộ và API bên ngoài.
- Các trường hợp thành công, lỗi và thứ tự tác động phụ quan trọng đều được kiểm tra.
- Các call site đã được cập nhật; đường chuyển tiếp tạm thời đã được loại bỏ khi không còn cần thiết.
- Bộ kiểm thử liên quan và các kiểm tra kiểu hoặc phân tích tĩnh của dự án đều đạt.

Refactor từng bước tạo ra một chuỗi thay đổi nhỏ có thể kiểm chứng. Khi hợp đồng hiện tại được ghi nhận trước, phụ thuộc được tách qua abstraction phù hợp và implementation được tiêm từ bên ngoài, các thành phần có thể thay đổi độc lập hơn. Nhờ vậy, việc thay đổi một chi tiết triển khai ít gây tác động dây chuyền và hệ thống dễ bảo trì hơn.
