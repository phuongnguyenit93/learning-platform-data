# Facade để cung cấp lối vào đơn giản và ổn định

**Chương:** Mẫu thiết kế hỗ trợ  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một subsystem thường gồm nhiều thành phần cộng tác: repository, bộ kiểm tra quyền, bộ chuyển đổi dữ liệu, dịch vụ tích hợp và các quy tắc điều phối. Nếu mọi caller phải biết từng thành phần, thứ tự gọi và cách xử lý lỗi, cấu trúc bên trong subsystem sẽ lan ra khắp ứng dụng. Khi subsystem thay đổi, nhiều caller có thể phải sửa theo.

Facade cung cấp một lối vào thống nhất, dễ sử dụng cho một subsystem. Caller gọi một số thao tác ở mức mục đích sử dụng; facade điều phối các thành phần bên trong và che giấu những bước không cần thiết đối với caller. Nhờ đó, subsystem có thể thay đổi cách tổ chức nội bộ trong khi giữ hợp đồng công khai ổn định.

Facade hỗ trợ thiết kế liên kết lỏng bằng cách giới hạn kiến thức mà caller cần có. Tuy nhiên, chỉ thêm một lớp facade chưa đủ tạo ra ranh giới tốt. Facade cần có phạm vi trách nhiệm rõ, hợp đồng diễn đạt đúng nhu cầu của caller và không để lộ các kiểu dữ liệu hoặc lỗi nội bộ không cần thiết.

## 1. Facade là gì?

Facade (*mặt tiền*) là một đối tượng hoặc module cung cấp giao diện đơn giản hơn cho một nhóm thành phần hoặc subsystem phức tạp. Nó là điểm truy cập thuận tiện cho những thao tác phổ biến và có thể điều phối nhiều lời gọi nội bộ thành một thao tác có ý nghĩa với caller.

Giả sử subsystem xuất tài liệu có các thành phần:

- `DocumentRepository` tải nội dung và metadata;
- `AccessPolicy` kiểm tra quyền xuất;
- `ConverterRegistry` chọn bộ chuyển đổi theo định dạng;
- `ExportStorage` lưu file đã tạo;
- `AuditLog` ghi nhận hoạt động.

Nếu mỗi caller phải tự gọi năm thành phần này, caller cần biết trình tự, kiểu dữ liệu, điều kiện lỗi và trách nhiệm giải phóng tài nguyên. Một `DocumentExportFacade` có thể cung cấp thao tác ở mức cao như `export_document(document_id, actor_id, format)` và quản lý các bước bên trong.

Facade không nhất thiết thay thế các thành phần subsystem. Nó tạo một bề mặt sử dụng ổn định hơn cho những caller không cần truy cập trực tiếp từng chi tiết.

## 2. Facade giảm liên kết bằng cách nào?

### 2.1. Giảm số chi tiết caller phải biết

Không có facade, một caller có thể cần biết:

1. Tải tài liệu và metadata từ repository.
2. Kiểm tra quyền của người yêu cầu.
3. Chọn converter phù hợp với định dạng đích.
4. Chuyển nội dung sang định dạng mới.
5. Lưu kết quả và ghi audit.
6. Chuyển các lỗi từ nhiều thành phần thành kết quả caller có thể xử lý.

Với facade, caller chỉ cần biết thao tác xuất tài liệu, dữ liệu đầu vào và kết quả được công bố. Các bước còn lại thuộc về subsystem.

### 2.2. Cô lập thay đổi triển khai

Giả sử subsystem đổi từ một thư viện PDF sang thư viện khác, thay cách lưu file, hoặc chia repository thành nhiều nguồn dữ liệu. Nếu facade giữ nguyên hợp đồng và ngữ nghĩa, caller vẫn gọi cùng thao tác.

Điều này không có nghĩa mọi thay đổi đều hoàn toàn vô hình. Nếu thay đổi làm khác định dạng đầu ra, quyền truy cập, thời gian hoàn tất hoặc loại lỗi mà caller được phép dựa vào, đó có thể là thay đổi hợp đồng cần quản lý. Facade chỉ giúp cô lập chi tiết nội bộ; nó không xóa nhu cầu tương thích API.

### 2.3. Tập trung điều phối tại đúng ranh giới

Facade có thể đảm nhiệm việc gọi các thành phần theo trình tự, tạo context dùng chung, chuyển đổi kết quả và chuẩn hóa lỗi. Khi quy trình được điều chỉnh, nhóm phát triển có một điểm tập trung để cập nhật.

Nếu logic điều phối chứa quy tắc nghiệp vụ quan trọng, hãy đặt quy tắc đó trong application service hoặc domain service phù hợp. Facade nên là lối vào của subsystem; nó không nên trở thành nơi chứa mọi quy tắc của toàn hệ thống.

## 3. Ví dụ: xuất tài liệu qua một facade

### 3.1. Cách caller phụ thuộc trực tiếp vào nhiều thành phần

Giả sử caller tự thực hiện toàn bộ quy trình:

```python
def download_document(document_id, actor_id, target_format, services):
    metadata = services.repository.get_metadata(document_id)
    if metadata is None:
        raise DocumentNotFound(document_id)

    if not services.access_policy.can_export(actor_id, metadata):
        raise ExportForbidden(document_id)

    converter = services.converters.for_format(target_format)
    if converter is None:
        raise UnsupportedExportFormat(target_format)

    content = services.repository.get_content(document_id)
    content = converter.convert(content)
    artifact = services.storage.save(
        document_id=document_id,
        format=target_format,
        content=content,
    )
    services.audit_log.record_export(actor_id, document_id, target_format)
    return artifact
```

Đoạn mã làm lộ nhiều chi tiết subsystem. Caller phải biết tên từng service, cấu trúc document, cách chọn converter và cách lưu artifact. Nếu một bước được thêm hoặc thay đổi, mọi caller tự triển khai quy trình tương tự có nguy cơ phải sửa.

### 3.2. Định nghĩa hợp đồng công khai của facade

Facade nên trả về một kiểu kết quả diễn đạt điều caller cần:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExportReceipt:
    artifact_id: str
    download_url: str
    media_type: str


class DocumentExportPort(Protocol):
    def export_document(
        self,
        document_id: str,
        actor_id: str,
        target_format: str,
    ) -> ExportReceipt:
        """Xuất tài liệu nếu người dùng có quyền và định dạng được hỗ trợ."""
        ...
```

Hợp đồng công khai xác định thao tác, đầu vào và kết quả. Các lỗi có ý nghĩa với caller cũng cần được định nghĩa, ví dụ `DocumentNotFound`, `ExportForbidden`, `UnsupportedExportFormat` và `ExportTemporarilyUnavailable`. Không nên để caller phải bắt exception riêng của thư viện chuyển đổi hoặc storage.

### 3.3. Cài đặt facade bằng cách điều phối subsystem

```python
class DocumentExportFacade:
    def __init__(
        self,
        repository,
        access_policy,
        converters,
        storage,
        audit_log,
    ):
        self._repository = repository
        self._access_policy = access_policy
        self._converters = converters
        self._storage = storage
        self._audit_log = audit_log

    def export_document(self, document_id, actor_id, target_format):
        metadata = self._repository.get_metadata(document_id)
        if metadata is None:
            raise DocumentNotFound(document_id)

        if not self._access_policy.can_export(actor_id, metadata):
            raise ExportForbidden(document_id)

        converter = self._converters.for_format(target_format)
        if converter is None:
            raise UnsupportedExportFormat(target_format)

        try:
            content = self._repository.get_content(document_id)
            content = converter.convert(content)
            artifact = self._storage.save(
                document_id=document_id,
                format=target_format,
                content=content,
            )
        except (ConverterUnavailable, StorageUnavailable) as exc:
            raise ExportTemporarilyUnavailable() from exc

        self._audit_log.record_export(actor_id, document_id, target_format)
        return ExportReceipt(
            artifact_id=artifact.id,
            download_url=artifact.download_url,
            media_type=artifact.media_type,
        )
```

Caller chỉ cần gọi facade:

```python
receipt = document_export.export_document(
    document_id="DOC-1042",
    actor_id="USER-18",
    target_format="pdf",
)
```

Caller không cần biết converter nào được chọn, storage dùng công nghệ gì hoặc audit được ghi ở đâu. Facade tập trung trình tự và chuyển một số lỗi hạ tầng thành lỗi có ý nghĩa với người sử dụng hợp đồng.

Trong ví dụ, `actor_id` phải đến từ ngữ cảnh xác thực đáng tin cậy của ứng dụng hoặc được xác minh ở inbound adapter; không nên tin một định danh người dùng tùy ý do client gửi lên. Facade cũng chỉ tải nội dung tài liệu sau khi đã kiểm tra quyền dựa trên metadata.

Đây là ví dụ rút gọn. Hệ thống thực tế cần xác định rõ chính sách audit khi xuất thất bại, quyền truy cập tại thời điểm nào, URL có thời hạn hay không và cách dọn file tạm nếu chuyển đổi hoặc lưu trữ lỗi. Nếu lưu artifact thành công nhưng ghi audit thất bại, hợp đồng phải quy định cách xử lý tình trạng một phần đó; không nên giả định các hệ thống độc lập tự động nằm trong cùng transaction.

## 4. Facade cần một hợp đồng ổn định

Facade giúp caller ít biết về subsystem, nhưng bề mặt công khai của facade chính là hợp đồng mới. Muốn hợp đồng ổn định, cần thiết kế có chủ đích.

### 4.1. Công bố thao tác theo mục đích của caller

Tên thao tác nên diễn đạt kết quả mà caller muốn đạt được, ví dụ `export_document()` hoặc `generate_monthly_statement()`. Tránh công bố hàng loạt method phản chiếu từng bước nội bộ như `load_converter()`, `prepare_storage()` hay `initialize_audit_writer()` nếu caller không cần điều khiển các bước đó.

Một facade tốt giúp caller diễn đạt ý định trong một lời gọi. Nếu caller vẫn phải gọi năm method theo thứ tự nhất định, facade chưa thực sự đơn giản hóa quy trình.

### 4.2. Giữ kiểu dữ liệu công khai độc lập với subsystem

Không nên trả trực tiếp ORM entity, response của SDK hoặc object nội bộ của converter nếu caller không cần chúng. Hãy tạo DTO hoặc value object nhỏ với ý nghĩa ổn định.

Ví dụ, `ExportReceipt` chỉ công bố mã artifact, URL tải và media type. Nếu caller nhận `StorageObject` của một thư viện cloud cụ thể, thay nhà cung cấp storage có thể làm caller phải sửa.

### 4.3. Quy định lỗi và trạng thái

Facade nên công bố những lỗi mà caller có thể xử lý có ý nghĩa. Ví dụ:

| Lỗi công khai | Ý nghĩa | Hành động caller có thể thực hiện |
|---|---|---|
| `DocumentNotFound` | Không có tài liệu được yêu cầu | Thông báo tài liệu không tồn tại |
| `ExportForbidden` | Người yêu cầu không có quyền xuất | Từ chối thao tác hoặc yêu cầu quyền phù hợp |
| `UnsupportedExportFormat` | Định dạng không được hỗ trợ | Hiển thị định dạng được phép |
| `ExportTemporarilyUnavailable` | Một dependency tạm thời không sẵn sàng | Có thể thử lại theo chính sách và giới hạn phù hợp |

Không nên bắt mọi exception rồi trả về một kết quả chung như `False`. Điều đó làm mất thông tin cần thiết để caller quyết định. Ngược lại, cũng không nên để toàn bộ exception nội bộ lọt qua facade, vì caller sẽ phụ thuộc vào công nghệ cụ thể.

### 4.4. Giữ cam kết về thời gian và tác dụng phụ

Nếu facade trả về `ExportReceipt`, caller cần biết artifact đã được lưu bền vững hay chỉ mới được xếp vào hàng đợi. Nếu thao tác bất đồng bộ, hợp đồng có thể trả về `ExportJobId` và cung cấp một thao tác tra cứu trạng thái.

Tương tự, cần làm rõ liệu gọi lặp có tạo nhiều artifact, audit event có thể bị ghi lặp và URL có thời hạn hay không. Những cam kết này là một phần của hợp đồng ổn định, dù cách triển khai bên trong thay đổi.

## 5. Facade và các mẫu thiết kế liên quan

Facade thường được dùng cùng các mẫu khác, nhưng vai trò của chúng khác nhau.

| Mẫu | Mục tiêu chính | Khác biệt với Facade |
|---|---|---|
| Adapter | Chuyển đổi một giao diện hoặc mô hình sang giao diện khác | Adapter tập trung vào tương thích; facade tập trung vào lối vào đơn giản cho subsystem |
| Proxy | Kiểm soát truy cập tới một đối tượng, ví dụ lazy loading, cache hoặc remote access | Proxy thường giữ hợp đồng gần với đối tượng được đại diện; facade có thể gộp nhiều thao tác |
| Decorator | Bổ sung hành vi cho một đối tượng mà không thay đổi giao diện chính | Decorator bọc một đối tượng để thêm trách nhiệm; facade gom nhiều thành phần thành một API thuận tiện |
| Dependency Injection | Cung cấp dependency từ bên ngoài | DI quyết định cách nối implementation; facade quyết định bề mặt sử dụng subsystem |
| Application Service | Điều phối một use case hoặc luồng nghiệp vụ | Có thể là phần triển khai bên trong facade; application service tập trung vào quy tắc và luồng ứng dụng |

Ví dụ, một `PaymentProviderAdapter` chuyển `PaymentRequest` nội bộ thành request của nhà cung cấp. Một `PaymentOperationsFacade` có thể cung cấp thao tác cao hơn như tạo thanh toán, kiểm tra trạng thái và hoàn tiền qua nhiều thành phần. Composition root dùng DI để nối facade với adapter cụ thể.

Không cần dùng tất cả các mẫu cùng lúc. Chọn mẫu theo vấn đề đang giải quyết: tương thích giao diện, kiểm soát truy cập, mở rộng hành vi, cung cấp dependency hay đơn giản hóa cách sử dụng.

## 6. Facade không phải là nơi gom mọi trách nhiệm

Một rủi ro phổ biến là facade phát triển thành *God Object*: một lớp biết mọi subsystem, chứa mọi quy tắc và phục vụ mọi caller. Khi đó, facade trở thành điểm phụ thuộc trung tâm và thay đổi ở một chức năng có thể ảnh hưởng các chức năng khác.

### 6.1. Giữ phạm vi theo subsystem hoặc khả năng

Nếu hệ thống có các khả năng độc lập như quản lý tài liệu, thanh toán và thông báo, có thể có các facade riêng cho từng subsystem hoặc nhóm thao tác có liên quan. Không nên tạo một `ApplicationFacade` khổng lồ chỉ vì nó tiện để inject vào mọi nơi.

### 6.2. Để quy tắc nghiệp vụ ở nơi sở hữu chúng

Facade có thể điều phối các bước, nhưng các invariant như điều kiện được hoàn tiền, cách tính thuế hoặc chuyển trạng thái đơn hàng cần thuộc domain model hoặc application service phù hợp.

Ví dụ, `RefundFacade.refund()` có thể gọi `OrderRepository`, `RefundPolicy` và `PaymentGateway`. Quy tắc xác định đơn hàng có đủ điều kiện hoàn tiền nên thuộc `RefundPolicy` hoặc use case, không nên bị giấu trong chuỗi `if` dài của một facade dùng chung cho nhiều chức năng.

### 6.3. Không tạo facade chỉ để đổi tên một lời gọi

Nếu một facade chỉ nhận tham số rồi chuyển nguyên xi sang một service duy nhất, không che giấu chi tiết, không tạo hợp đồng hữu ích và không tập trung điều phối, nó có thể chỉ thêm một bước điều hướng.

Trước khi thêm facade, hãy xác định caller đang phải biết những chi tiết nào và facade sẽ loại bỏ hoặc ổn định những chi tiết nào. Nếu không có câu trả lời cụ thể, có thể chưa cần lớp mới.

## 7. Kiểm thử facade qua hợp đồng công khai

Facade là ranh giới mà caller sử dụng, vì vậy test nên xác nhận hành vi qua API công khai thay vì kiểm tra cấu trúc nội bộ của nó.

### 7.1. Unit test với các dependency giả

Có thể truyền fake repository, policy, converter, storage và audit log để kiểm tra các tình huống chính:

```python
def test_export_document_returns_receipt(
    document_export_facade,
    sample_document,
):
    receipt = document_export_facade.export_document(
        document_id=sample_document.id,
        actor_id="USER-18",
        target_format="pdf",
    )

    assert receipt.artifact_id == "ART-1"
    assert receipt.media_type == "application/pdf"


def test_export_rejects_unauthorized_actor(
    document_export_facade_with_denied_policy,
):
    with pytest.raises(ExportForbidden):
        document_export_facade_with_denied_policy.export_document(
            document_id="DOC-1042",
            actor_id="USER-18",
            target_format="pdf",
        )
```

Test nên bao phủ cả trường hợp không tìm thấy tài liệu, không có quyền, định dạng không hỗ trợ, converter lỗi và storage tạm thời không sẵn sàng. Với từng trường hợp, kiểm tra tác dụng phụ phù hợp: ví dụ không gọi storage khi quyền bị từ chối.

### 7.2. Kiểm tra thứ tự và tác dụng phụ cần thiết

Nếu hợp đồng yêu cầu kiểm tra quyền trước khi đọc nội dung nhạy cảm, test cần xác nhận thứ tự đó. Nếu audit phải được ghi cho mọi lần xuất thành công, test cần xác nhận audit được thực hiện. Không cần kiểm tra mọi lời gọi helper nội bộ; chỉ kiểm tra thứ tự và tác dụng phụ mà hợp đồng cam kết.

### 7.3. Integration test cho adapter và subsystem

Unit test với fake không chứng minh converter thật tạo file hợp lệ hoặc storage thật lưu được artifact. Nên có integration test chọn lọc để xác nhận các adapter quan trọng và cách chúng được nối trong composition root.

Nếu thay implementation bên trong mà test caller vẫn qua, đó là bằng chứng hữu ích rằng facade đang che giấu được chi tiết. Nếu test thất bại vì caller phụ thuộc vào kiểu nội bộ hoặc trạng thái không được công bố, cần xem lại ranh giới.

## 8. Giữ facade ổn định khi subsystem phát triển

Facade chỉ đem lại lợi ích dài hạn nếu hợp đồng của nó được quản lý như một API.

### 8.1. Thêm khả năng mà không phá caller hiện tại

Khi cần thêm định dạng xuất, có thể bổ sung hỗ trợ bên trong registry và giữ nguyên `export_document()`. Nếu cần một tùy chọn mới, hãy xem xét giá trị mặc định tương thích và xác định rõ tác động của nó.

Tránh thay đổi âm thầm ý nghĩa tham số, đơn vị, lỗi hoặc thời điểm hoàn tất. Nếu thay đổi không tương thích là bắt buộc, hãy tạo phiên bản hợp đồng mới hoặc một giai đoạn chuyển tiếp có thông báo rõ.

### 8.2. Không đưa chi tiết nội bộ vào hợp đồng vì tiện

Một caller yêu cầu `ExportReceipt` không nên nhận toàn bộ object converter hoặc storage chỉ để lấy một trường. Nếu caller bắt đầu dùng thuộc tính nội bộ, các thuộc tính đó trở thành phụ thuộc ngầm và làm việc thay implementation khó hơn.

### 8.3. Theo dõi consumer và mức sử dụng API

Trước khi xóa một thao tác facade cũ, xác định consumer nào còn sử dụng, thông báo thời gian ngừng hỗ trợ và cung cấp cách chuyển đổi. Với API nội bộ, có thể dùng tìm kiếm codebase và contract test; với API công khai, cần quy trình versioning và deprecation phù hợp.

## 9. Khi nào nên và không nên dùng Facade?

| Tình huống | Đánh giá |
|---|---|
| Caller phải gọi nhiều subsystem theo cùng một quy trình phổ biến | Facade có thể gom trình tự thành một thao tác ổn định |
| Nhiều caller lặp lại cùng logic kết nối các thành phần | Facade giúp loại bỏ logic điều phối trùng lặp |
| Subsystem phức tạp nhưng caller chỉ cần một tập khả năng nhỏ | Facade tạo bề mặt đơn giản theo nhu cầu caller |
| Chi tiết subsystem thay đổi thường xuyên nhưng hợp đồng sử dụng có thể giữ ổn định | Facade giúp cô lập thay đổi nội bộ |
| Caller cần quyền kiểm soát chi tiết hoặc thao tác chuyên biệt | Có thể cung cấp API chuyên biệt song song thay vì ép mọi trường hợp qua facade tổng quát |
| Chỉ có một lời gọi đơn giản tới một service ổn định | Facade có thể không mang lại lợi ích đủ lớn |
| Facade phải biết quá nhiều module và chứa nhiều quy tắc không liên quan | Cần tách theo capability hoặc chuyển quy tắc về đúng domain/application service |

Facade không nên cản trở những caller thực sự cần khả năng chuyên sâu. Có thể cung cấp một lối vào đơn giản cho use case phổ biến và giữ các API chuyên biệt cho những tình huống có lý do rõ ràng.

## 10. Quy trình thiết kế một facade

Khi subsystem có nhiều thành phần và caller đang phụ thuộc vào chi tiết nội bộ, có thể thực hiện theo các bước:

1. **Xác định caller và mục đích sử dụng.** Liệt kê các luồng phổ biến mà caller cần hoàn thành.
2. **Tìm các chi tiết đang bị lộ.** Ghi nhận service nội bộ, thứ tự gọi, kiểu dữ liệu, lỗi và cấu hình mà caller phải biết.
3. **Chọn phạm vi facade.** Xác định một subsystem hoặc capability có trách nhiệm thống nhất.
4. **Thiết kế hợp đồng công khai.** Đặt tên thao tác theo mục đích, chọn đầu vào/kết quả tối thiểu và quy định lỗi, tác dụng phụ, thời điểm hoàn tất.
5. **Ủy quyền cho thành phần sở hữu trách nhiệm.** Facade điều phối; domain và application service giữ quy tắc nghiệp vụ; adapter xử lý chi tiết công nghệ.
6. **Nối dependency ở composition root.** Dùng DI để cung cấp các thành phần nội bộ phù hợp.
7. **Kiểm thử qua API facade.** Bao phủ thành công, lỗi, thứ tự quan trọng và tác dụng phụ theo hợp đồng.
8. **Quản lý tương thích khi phát triển.** Kiểm tra consumer trước khi đổi hoặc xóa thao tác công khai.

Trong review, hãy hỏi: facade giúp caller quên những chi tiết nào, hợp đồng này do ai sở hữu và một thay đổi nội bộ cụ thể có còn buộc caller sửa không? Câu trả lời cần gắn với hành vi và ví dụ sử dụng, không chỉ với số lượng lớp đã tạo.

## 11. Kết luận

Facade cung cấp một lối vào đơn giản cho subsystem có nhiều thành phần cộng tác. Nó giảm liên kết bằng cách tập trung điều phối, giới hạn kiểu dữ liệu và lỗi được công bố, đồng thời che giấu chi tiết triển khai mà caller không cần biết.

Để facade giữ được sự ổn định, hãy thiết kế hợp đồng theo mục đích sử dụng, giới hạn phạm vi trách nhiệm, để quy tắc nghiệp vụ ở đúng nơi sở hữu và kiểm thử qua API công khai. DI có thể được dùng để nối các dependency nội bộ; adapter có thể chuyển đổi công nghệ ở biên. Khi các vai trò được phân định rõ, subsystem có thể thay đổi cách tổ chức bên trong mà caller vẫn sử dụng một lối vào quen thuộc và có ý nghĩa.
