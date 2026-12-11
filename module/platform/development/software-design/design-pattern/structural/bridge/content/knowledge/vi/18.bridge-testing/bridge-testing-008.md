# Cân bằng độ bao phủ ma trận với chi phí chạy kiểm thử khi số tổ hợp lớn

Bridge tách hai chiều biến thể: abstraction và implementation. Khi số loại abstraction và concrete implementor tăng, số tổ hợp cần xem xét cũng tăng. Nếu có m loại abstraction và n implementor, kiểm thử tích Descartes đầy đủ có tối đa \(m \times n\) cặp. Khi mỗi lần chạy integration test cần khởi động dịch vụ, tạo tài nguyên hoặc gọi backend chậm, kiểm thử mọi cặp trong mọi lần build có thể tốn thời gian đáng kể.

Chiến lược phù hợp là phân tầng kiểm thử và chọn độ bao phủ theo rủi ro. Hãy kiểm thử quy tắc của abstraction độc lập với backend, kiểm tra hợp đồng chung trên từng concrete implementor, rồi dùng một tập integration test có chủ đích để xác minh các cặp quan trọng. Khi có thêm yếu tố cấu hình, pairwise testing có thể giảm số kịch bản; tuy nhiên, với đúng hai trục Bridge và yêu cầu bao phủ mọi cặp abstraction–implementor, pairwise vẫn cần toàn bộ tích Descartes.

## 1. Vì sao ma trận Bridge làm tăng chi phí?

Giả sử một hệ thống xuất báo cáo có bốn loại abstraction:

- InvoiceReport: báo cáo hóa đơn.
- AuditReport: báo cáo kiểm toán.
- InventoryReport: báo cáo tồn kho.
- UsageReport: báo cáo mức sử dụng.

Phía implementation có năm renderer:

- PdfRenderer.
- HtmlRenderer.
- CsvRenderer.
- JsonRenderer.
- ArchiveRenderer.

Nếu mọi renderer đều hỗ trợ mọi loại báo cáo, ma trận có \(4 \times 5 = 20\) cặp. Khi số loại báo cáo tăng lên tám và số renderer tăng lên bảy, số cặp là 56. Mỗi cặp có thể cần kiểm tra tạo dữ liệu, định dạng đầu ra, xử lý lỗi và tài nguyên riêng.

~~~mermaid
flowchart LR
    A[Abstraction: 4 loại báo cáo] --> C[Ma trận ghép]
    I[Implementor: 5 renderer] --> C
    C --> T[20 cặp integration tối đa]
    T --> R[Thời gian chạy và bảo trì tăng]
~~~

Ma trận không có nghĩa mọi cặp đều phải chạy cùng một bộ kiểm thử nặng. Mỗi tầng kiểm thử trả lời một câu hỏi khác nhau:

| Tầng kiểm thử | Câu hỏi | Phạm vi |
|---|---|---|
| Unit test abstraction | Quy tắc nghiệp vụ và dữ liệu gửi sang implementor có đúng không? | Mỗi abstraction, dùng fake implementor |
| Contract test implementor | Concrete implementor có tuân thủ hợp đồng chung không? | Mỗi concrete implementor |
| Integration test | Một abstraction cụ thể có phối hợp đúng với implementor cụ thể không? | Các cặp được chọn theo rủi ro |
| End-to-end test | Luồng của người dùng tạo ra kết quả đúng trong môi trường gần thực tế không? | Một số luồng đại diện quan trọng |

Phân tầng như vậy giúp phát hiện lỗi tại nơi gần nguyên nhân, đồng thời tránh chạy toàn bộ ma trận với chi phí của end-to-end test.

## 2. Phân biệt độ bao phủ trục và độ bao phủ cặp

Đừng chỉ đếm số lớp đã được thực thi. Với Bridge, cần biết đã kiểm tra được những gì:

- **Độ bao phủ abstraction:** mỗi refined abstraction đã được kiểm thử quy tắc riêng chưa?
- **Độ bao phủ implementor:** mỗi concrete implementor đã được kiểm tra hợp đồng chưa?
- **Độ bao phủ cặp:** mỗi cặp abstraction–implementor nào đã chạy qua integration test?
- **Độ bao phủ rủi ro:** các cặp có hậu quả lỗi cao đã được kiểm tra ở mức đủ sâu chưa?

Gọi A là tập abstraction, I là tập implementor và V là tập các cặp hợp lệ theo nghiệp vụ, với \(V \subseteq A \times I\). Tập cặp đã chạy integration test là S. Độ bao phủ cặp có thể tính:

\[
Coverage_{pair} = \frac{|S \cap V|}{|V|} \times 100\%
\]

Ví dụ, có 20 cặp hợp lệ và đã kiểm thử integration 8 cặp thì độ bao phủ cặp là 40%. Con số này không nói rằng 60% còn lại chắc chắn có lỗi; nó cho biết rõ phần ma trận chưa được chạy trực tiếp.

Nếu các cặp có mức rủi ro khác nhau, có thể tính thêm độ bao phủ có trọng số:

\[
Coverage_{risk} =
\frac{\sum_{c \in S \cap V} w(c)}
{\sum_{c \in V} w(c)} \times 100\%
\]

Trong đó w(c) là trọng số rủi ro của một cặp. Trọng số cần dựa trên hậu quả khi lỗi xảy ra, xác suất lỗi, độ mới của code và lịch sử sự cố; không gán số chỉ để làm đẹp báo cáo. Hai chỉ số này bổ sung cho nhau: độ bao phủ cặp cho biết phạm vi đã chạy, còn độ bao phủ rủi ro cho biết phần quan trọng đã được ưu tiên đến đâu.

## 3. Kiểm thử từng Abstraction bằng fake Implementor

Abstraction chịu trách nhiệm về quy tắc nghiệp vụ, cách tạo dữ liệu và thời điểm ủy quyền. Các hành vi này có thể kiểm thử mà không cần chạy mọi backend thật.

Ví dụ, InvoiceReport tạo ReportData rồi gọi ReportRenderer.render(...). Một fake renderer ghi nhận dữ liệu nhận được:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;
    private int callCount;

    @Override
    public void render(ReportData data) {
        received = data;
        callCount++;
    }

    ReportData received() {
        return received;
    }

    int callCount() {
        return callCount;
    }
}
~~~

Một unit test cho abstraction có thể xác minh:

~~~java
@Test
void invoiceBuildsExpectedDataAndDelegatesOnce() {
    RecordingRenderer renderer = new RecordingRenderer();
    Report report = new InvoiceReport(
            renderer, "INV-42", "Nguyen An", 250_000L);

    report.export();

    assertEquals(1, renderer.callCount());
    assertEquals("Hóa đơn INV-42", renderer.received().getTitle());
    assertTrue(renderer.received().getLines().contains("Tổng tiền: 250000 VND"));
}
~~~

Đây là kiểm thử minh họa với JUnit 5; tên getter và kiểu dữ liệu cần khớp với mã của dự án. Fake không kiểm tra PDF hay HTML có hợp lệ không. Nó kiểm tra đúng trách nhiệm của abstraction: tạo dữ liệu đúng và ủy quyền đúng. Khi có mười loại báo cáo, ta có thể kiểm thử từng loại bằng fake mà không phải khởi động mười renderer.

Các trường hợp cần ưu tiên cho mỗi abstraction:

- Dữ liệu hợp lệ và dữ liệu biên.
- Quy tắc nghiệp vụ riêng của loại abstraction.
- Dữ liệu truyền qua implementor có đủ trường và đúng định dạng trung lập.
- Số lần ủy quyền và cách xử lý khi implementor báo lỗi.
- Trạng thái nghiệp vụ sau thành công hoặc thất bại, nếu abstraction có quản lý trạng thái.

## 4. Chạy Contract Test trên từng Concrete Implementor

Mọi concrete implementor phải tuân thủ cùng một hợp đồng. Thay vì viết một bộ kiểm thử gần giống nhau cho từng renderer, hãy xây dựng một contract test suite có thể chạy với từng implementation.

Ví dụ hợp đồng ReportRenderer có thể yêu cầu:

1. Nhận dữ liệu hợp lệ và tạo đầu ra có nội dung tương ứng.
2. Không làm mất hoặc đảo thứ tự các dòng nếu hợp đồng yêu cầu giữ thứ tự.
3. Xử lý tiêu đề và nội dung rỗng theo quy tắc đã công bố.
4. Trả lỗi rõ ràng khi không thể tạo đầu ra.
5. Không sửa dữ liệu đầu vào bất biến.

Với JUnit 5, có thể định nghĩa một contract test cơ sở và cung cấp renderer qua factory:

~~~java
abstract class ReportRendererContractTest {
    protected abstract ReportRenderer createRenderer();

    @Test
    void rendersTitleAndLines() {
        ReportRenderer renderer = createRenderer();
        ReportData data = new ReportData(
                "Báo cáo thử nghiệm",
                List.of("Dòng A", "Dòng B"));

        RenderedDocument result = renderAndCapture(renderer, data);

        assertTrue(result.contains("Báo cáo thử nghiệm"));
        assertTrue(result.contains("Dòng A"));
        assertTrue(result.contains("Dòng B"));
    }

    @Test
    void rejectsNullData() {
        ReportRenderer renderer = createRenderer();

        assertThrows(IllegalArgumentException.class,
                () -> renderer.render(null));
    }

    protected abstract RenderedDocument renderAndCapture(
            ReportRenderer renderer, ReportData data);
}
~~~

Mỗi renderer cụ thể cung cấp factory và cách thu đầu ra phù hợp:

~~~java
final class PdfRendererContractTest extends ReportRendererContractTest {
    @Override
    protected ReportRenderer createRenderer() {
        return new PdfRenderer(new InMemoryPdfTarget());
    }

    @Override
    protected RenderedDocument renderAndCapture(
            ReportRenderer renderer, ReportData data) {
        return ((PdfRenderer) renderer).renderForTest(data);
    }
}
~~~

Đoạn mã là khung minh họa: RenderedDocument, InMemoryPdfTarget và renderForTest là fixture hoặc API kiểm thử do dự án cung cấp. Có thể dùng cùng contract suite cho HTML, CSV hoặc JSON. Nếu output có định dạng khác nhau, contract nên kiểm tra các bất biến chung hoặc dùng một hàm đọc/chuẩn hóa đầu ra thay vì so sánh chuỗi byte giống hệt nhau.

Contract test giúp phát hiện một implementor không tuân thủ hợp đồng trước khi ghép nó với nhiều abstraction. Nó không thay thế integration test: hai thành phần riêng lẻ có thể đúng hợp đồng nhưng vẫn không tương thích ở một chi tiết phối hợp cụ thể.

## 5. Chọn cặp Integration Test theo rủi ro

Sau khi có unit test cho từng abstraction và contract test cho từng implementor, hãy chọn các cặp cần chạy cùng nhau. Không nên chọn ngẫu nhiên hoàn toàn. Một cặp đáng ưu tiên nếu:

- Nó phục vụ luồng nghiệp vụ có hậu quả cao, ví dụ hóa đơn tài chính hoặc báo cáo kiểm toán bắt buộc.
- Implementor vừa được thêm, thay SDK, thay cấu hình hoặc sửa thuật toán.
- Abstraction vừa thay đổi cách tạo dữ liệu, kích thước payload hoặc quy tắc mã hóa.
- Hai phía có giới hạn tương tác riêng, chẳng hạn renderer CSV không hỗ trợ kiểu dữ liệu lồng nhau.
- Cặp đó từng gây lỗi production hoặc có nhiều bug lịch sử.
- Nó đại diện cho một đường biên quan trọng như dữ liệu lớn, Unicode, ký tự đặc biệt hoặc lỗi backend.

Ví dụ chọn 8 cặp trong ma trận 4 × 5:

| Cặp | Lý do chọn | Mức ưu tiên |
|---|---|---|
| Invoice + PDF | Luồng hóa đơn quan trọng, kiểm tra định dạng in | Cao |
| Invoice + CSV | Xuất dữ liệu tài chính để đối soát | Cao |
| Audit + PDF | Báo cáo tuân thủ, cần bố cục đúng | Cao |
| Audit + Archive | Lưu trữ dài hạn, có chính sách nén | Cao |
| Inventory + CSV | Xuất bảng dữ liệu lớn, kiểm tra dấu phân cách | Cao |
| Inventory + JSON | Kiểm tra dữ liệu có cấu trúc | Trung bình |
| Usage + HTML | Luồng dashboard phổ biến | Trung bình |
| Usage + PDF | Cặp đại diện cho loại abstraction và renderer ít thay đổi | Thấp |

Đây chỉ là một ví dụ về cách ghi lý do. Trong dự án thật, lựa chọn phải dựa trên rủi ro và các ràng buộc tương thích đã biết. Nếu mọi cặp đều được hỗ trợ và một cặp chưa được chọn, hãy ghi nhận rõ rằng nó chưa có integration coverage.

## 6. Hiểu đúng Pairwise Testing trong ma trận Bridge

Pairwise testing chọn các kịch bản sao cho mọi cặp giá trị của các yếu tố được xét ít nhất một lần. Kỹ thuật này hữu ích khi hệ thống có nhiều yếu tố cấu hình, ví dụ:

- Loại abstraction.
- Concrete implementor.
- Ngôn ngữ.
- Kích thước dữ liệu.
- Chế độ cấu hình.
- Nền tảng chạy.

Tuy nhiên, cần chú ý một điểm toán học: nếu chỉ có đúng hai yếu tố là abstraction và implementor, và yêu cầu bao phủ mọi cặp giá trị giữa chúng, mọi cặp trong tích \(A \times I\) đều phải xuất hiện. Pairwise không thể giảm số cặp đó.

Pairwise có thể giảm số kịch bản khi còn các yếu tố thứ ba trở lên. Ví dụ, thay vì chạy mọi tổ hợp của 4 loại báo cáo × 5 renderer × 3 locale × 2 kích thước payload × 2 chế độ nén (240 kịch bản), có thể dùng covering array để chọn một tập nhỏ bảo đảm mọi cặp giá trị giữa các yếu tố được xét xuất hiện. Khi đó, vẫn phải bổ sung các trường hợp rủi ro cao và các ràng buộc nghiệp vụ không thể biểu diễn chỉ bằng pairwise.

~~~mermaid
flowchart TD
    A[Liệt kê các yếu tố và miền giá trị] --> B[Loại tổ hợp không hợp lệ theo nghiệp vụ]
    B --> C[Tạo tập kịch bản pairwise]
    C --> D[Bổ sung trường hợp rủi ro cao]
    D --> E[Chạy integration test]
    E --> F{Có lỗi hoặc thiếu bao phủ?}
    F -- Có --> G[Thêm kịch bản có mục tiêu]
    G --> E
    F -- Không --> H[Ghi nhận phạm vi và giới hạn bao phủ]
~~~

Không dùng pairwise như lời khẳng định rằng mọi lỗi tương tác đều đã được phát hiện. Một lỗi có thể chỉ xuất hiện khi ba hoặc bốn điều kiện đồng thời xảy ra. Với các luồng có rủi ro cao, hãy bổ sung kiểm thử 3-way, kiểm thử tổ hợp cụ thể hoặc kiểm thử đầy đủ cho nhóm nhỏ.

## 7. Xử lý các tổ hợp không hợp lệ

Không phải mọi abstraction đều tương thích với mọi implementor. Ví dụ, một ArchiveRenderer chỉ hỗ trợ báo cáo đã được chuẩn hóa, còn LiveDashboardReport cần cập nhật liên tục và không thể xuất thành archive tĩnh.

Hãy mô hình hóa tập cặp hợp lệ V, thay vì giả định tất cả m × n cặp đều có thể chạy:

| Abstraction | PDF | HTML | CSV | Archive |
|---|---:|---:|---:|---:|
| Invoice | Hợp lệ | Hợp lệ | Hợp lệ | Hợp lệ |
| Audit | Hợp lệ | Hợp lệ | Hợp lệ | Hợp lệ |
| Inventory | Hợp lệ | Hợp lệ | Hợp lệ | Hợp lệ |
| LiveDashboard | Hợp lệ | Hợp lệ | Hợp lệ | Không hỗ trợ |

Ô “Không hỗ trợ” cần được xử lý rõ. Nếu client không được phép tạo tổ hợp đó, factory hoặc cấu hình nên từ chối sớm. Nếu implementor có thể nhận dữ liệu nhưng không hỗ trợ một capability, hợp đồng cần mô tả cách báo lỗi hoặc cách kiểm tra capability. Không nên để kiểm thử thất bại do một tổ hợp vốn không hợp lệ theo thiết kế.

Tuy nhiên, đừng đánh dấu một cặp là không hợp lệ chỉ để giảm số lượng test. Mỗi ràng buộc phải có lý do nghiệp vụ hoặc kỹ thuật có thể kiểm chứng, và nên có kiểm thử xác nhận hệ thống từ chối tổ hợp đó đúng cách.

## 8. Phân tầng bộ kiểm thử theo tốc độ và mục tiêu

Một pipeline có thể chia thành các tầng sau:

| Tầng | Nội dung | Tần suất gợi ý | Mục tiêu |
|---|---|---|---|
| Nhanh (PR) | Unit test abstraction, contract test nhẹ, một số integration smoke | Mỗi pull request | Phản hồi nhanh về quy tắc và hợp đồng |
| Mở rộng (CI chính) | Các cặp integration rủi ro cao, dữ liệu biên, backend thật hoặc container | Mỗi lần merge hoặc build chính | Phát hiện lỗi phối hợp có xác suất cao |
| Đầy đủ (nightly) | Ma trận cặp hợp lệ, tổ hợp cấu hình, kiểm thử tương thích nhiều phiên bản | Hằng đêm hoặc theo lịch | Tăng độ bao phủ với chi phí chạy lớn |
| Trước phát hành | Các luồng end-to-end quan trọng, phục hồi lỗi, dữ liệu lớn và môi trường gần production | Trước release | Xác minh hành vi tổng thể và rủi ro còn lại |

Tần suất là gợi ý, không phải quy tắc cứng. Nếu một thay đổi tác động trực tiếp đến renderer cụ thể, cần chạy ngay các contract test và integration test liên quan trong pull request. Có thể chạy full matrix theo lịch, nhưng không nên trì hoãn một kiểm thử có liên quan trực tiếp đến thay đổi vừa thực hiện.

Đặt ngưỡng thời gian cho từng tầng và theo dõi thời gian thực tế. Khi test chậm, hãy xác định phần tốn thời gian là khởi động backend, tạo dữ liệu, gọi mạng hay chờ retry. Có thể dùng test double cho unit test, in-memory target cho contract test và chỉ dùng dịch vụ thật ở các integration test cần xác minh giao thức hoặc cấu hình thực.

## 9. Tối ưu chi phí mà không làm mất ý nghĩa kiểm thử

Một số cách giảm thời gian có thể áp dụng đồng thời:

**Tái sử dụng fixture an toàn.** Dùng dữ liệu mẫu bất biến và factory chung để tránh tạo lại cấu trúc phức tạp cho từng cặp. Không chia sẻ trạng thái mutable giữa các test nếu có thể gây phụ thuộc thứ tự.

**Khởi động backend một lần cho một nhóm test.** Nếu renderer cần container hoặc dịch vụ giả lập, có thể dùng fixture theo lớp hoặc theo suite. Mỗi test vẫn phải có dữ liệu và vùng lưu riêng để không đọc kết quả của test khác.

**Chạy song song khi tài nguyên cho phép.** Các cặp độc lập có thể chạy song song, nhưng cần tránh xung đột cổng, tên tệp, bucket, dữ liệu dùng chung và giới hạn rate của dịch vụ.

**Dùng snapshot hoặc chuẩn hóa đầu ra.** Với PDF hoặc HTML, so sánh toàn bộ byte có thể tạo test dễ vỡ do timestamp, metadata hoặc thứ tự thuộc tính. Hãy kiểm tra nội dung, cấu trúc và thuộc tính nghiệp vụ quan trọng; dùng snapshot có kiểm soát khi bố cục chính xác là yêu cầu.

**Phân loại test theo chi phí.** Unit test không nên gọi mạng. Contract test có thể dùng target giả. Integration test mới cần backend thật hoặc container. End-to-end test giữ số lượng nhỏ và tập trung vào luồng quan trọng.

**Không bỏ qua test chỉ vì chậm.** Nếu một cặp có rủi ro cao hoặc từng gây lỗi nghiêm trọng, hãy tối ưu cách chạy, cô lập fixture hoặc phân lịch phù hợp thay vì xóa khỏi ma trận mà không ghi nhận.

## 10. Ví dụ chọn tập test có mục tiêu

Giả sử có ba abstraction (Invoice, Audit, Inventory) và ba implementor (PDF, HTML, CSV). Có chín cặp hợp lệ. Nhóm phát triển có thể thiết kế:

1. Ba unit test abstraction, mỗi loại dùng RecordingRenderer.
2. Ba contract test suite, mỗi concrete renderer chạy cùng bộ quy tắc implementor.
3. Bốn integration test cho các cặp rủi ro cao hoặc có định dạng đặc thù.
4. Một test từ chối tổ hợp không hỗ trợ nếu có ràng buộc capability.
5. Một nightly job chạy đủ chín cặp khi thời gian cho phép.

| Hạng mục | Số nhóm/kịch bản minh họa | Có thay thế kiểm thử khác không? |
|---|---:|---|
| Unit test abstraction | 3 | Không thay thế contract hoặc integration |
| Contract test implementor | 3 | Không chứng minh mọi cặp phối hợp |
| Integration test trong PR | 4 | Chỉ bao phủ các cặp được chọn |
| Full matrix nightly | 9 cặp | Bổ sung độ bao phủ cặp trực tiếp |

Không cộng các số này thành một phần trăm duy nhất vì chúng đo những mục tiêu khác nhau. Hãy báo cáo riêng: bao nhiêu abstraction đã có unit test, bao nhiêu implementor đã qua contract suite, bao nhiêu cặp hợp lệ đã chạy integration và những cặp rủi ro cao nào còn thiếu.

## 11. Khi nào nên chạy toàn bộ ma trận?

Kiểm thử toàn bộ tích Descartes vẫn là lựa chọn tốt khi:

- Số cặp hợp lệ nhỏ và thời gian chạy chấp nhận được.
- Backend có hành vi khác nhau đáng kể tùy loại abstraction.
- Các cặp có rủi ro cao hoặc có yêu cầu tuân thủ phải chứng minh trực tiếp.
- Vừa thay đổi hợp đồng implementor hoặc mô hình dữ liệu chung.
- Vừa thêm abstraction hoặc implementor mới và cần xác minh khả năng thay thế với tất cả đối tác hợp lệ.
- Hệ thống từng có lỗi chỉ xuất hiện ở một cặp cụ thể.

Nếu toàn bộ ma trận mất ít thời gian, việc đơn giản hóa pipeline bằng cách chạy tất cả có thể dễ bảo trì hơn một cơ chế chọn test phức tạp. Chỉ tối ưu khi chi phí đo được đủ lớn và cách chọn tập test có thể giải thích, tái tạo.

## 12. Checklist thiết kế chiến lược kiểm thử

Trước khi chốt chiến lược cho một module Bridge, hãy xác nhận:

1. Đã liệt kê mọi abstraction, concrete implementor và các cặp hợp lệ.
2. Mỗi abstraction có unit test với fake implementor để kiểm tra quy tắc và dữ liệu ủy quyền.
3. Mỗi concrete implementor chạy cùng contract test suite.
4. Các cặp integration được chọn theo rủi ro, lịch sử lỗi và thay đổi gần đây.
5. Các cặp không hợp lệ có ràng buộc rõ và được kiểm tra từ chối đúng cách.
6. Pairwise chỉ được dùng khi có từ ba yếu tố trở lên hoặc có bài toán tổ hợp phù hợp; không dùng nó để tuyên bố đã bao phủ ít hơn toàn bộ cặp của hai trục Bridge.
7. Tầng PR, CI mở rộng, nightly và pre-release có mục tiêu cùng thời gian chạy được theo dõi.
8. Báo cáo phân biệt độ bao phủ abstraction, implementor, cặp và rủi ro.
9. Các test song song không dùng chung tài nguyên mutable hoặc dữ liệu có thể xung đột.
10. Có thể chạy lại một cặp thất bại độc lập để tái hiện và chẩn đoán lỗi.

Bridge làm số cách ghép tăng theo số biến thể, nhưng không bắt buộc mọi lần build phải chạy mọi kiểm thử ở cùng một mức chi phí. Unit test abstraction và contract test implementor xác minh từng trục; integration test xác minh các cặp được chọn; full matrix theo lịch hoặc trước phát hành bổ sung độ bao phủ khi cần. Hãy ghi rõ phần đã kiểm tra và phần còn lại, để tối ưu thời gian mà vẫn giữ được bằng chứng đáng tin cậy về khả năng phối hợp của hai phía.
