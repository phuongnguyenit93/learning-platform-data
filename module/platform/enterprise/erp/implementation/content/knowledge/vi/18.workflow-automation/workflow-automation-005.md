# Thử tự động hóa một bước lặp có quy tắc rõ ràng rồi so sánh đầu ra với cách xử lý thủ công

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn một bước công việc lặp lại, có đầu vào và quy tắc rõ, phù hợp để thử tự động hóa trong quy trình ERP.
2. Mô tả quy trình thủ công hiện tại, điểm bắt đầu/kết thúc, dữ liệu đầu vào, quyết định của người xử lý và kết quả cần tạo.
3. Viết quy tắc tự động hóa có thứ tự ưu tiên, điều kiện ngoại lệ, cách xử lý dữ liệu thiếu/sai và tiêu chí dừng.
4. Thiết kế thử nghiệm có kiểm soát với cùng bộ dữ liệu, cùng thời điểm tham chiếu và cùng tiêu chí để so sánh kết quả thủ công với kết quả tự động.
5. Đánh giá độ chính xác, tỷ lệ ngoại lệ, thời gian xử lý, công sức rà soát, khả năng truy vết và rủi ro vận hành.
6. Quyết định tiếp tục, điều chỉnh, mở rộng hoặc dừng tự động hóa dựa trên bằng chứng và mức độ rủi ro nghiệp vụ.
7. Thiết kế kiểm soát con người, quyền truy cập, nhật ký, xử lý lỗi và phương án quay lại quy trình thủ công trước khi đưa automation vào vận hành.

Bài thuộc chương **Workflow và tự động hóa** của **ERP_IMPLEMENTATION**. Dự án ERP cần phối hợp quy trình liên phòng ban, tích hợp, phân quyền, dữ liệu, kiểm thử, chuyển đổi và hỗ trợ vận hành. Tự động hóa một bước lặp có quy tắc rõ có thể giảm thao tác thủ công và giúp kết quả nhất quán, nhưng chỉ có giá trị khi quy tắc đúng, dữ liệu đáng tin, ngoại lệ được chuyển đúng người và đầu ra được kiểm chứng.

## 1. Mục tiêu của một thử nghiệm tự động hóa

Một thử nghiệm tự động hóa nhỏ nên trả lời được bốn câu hỏi:

- **Bước nào đang lặp lại?** Ví dụ phân loại đơn mua còn mở, kiểm tra trường bắt buộc, tổng hợp hóa đơn chưa đối chiếu hoặc tạo danh sách giao dịch chờ xử lý.
- **Quy tắc nào đủ rõ để máy thực hiện?** Đầu vào, điều kiện, thứ tự xử lý và đầu ra có thể mô tả mà không cần phán đoán tùy ý.
- **Đầu ra có đúng và hữu ích hơn không?** Kết quả phải so được với cách thủ công trên cùng dữ liệu và cùng quy tắc.
- **Điều gì vẫn cần con người quyết định?** Các trường hợp thiếu dữ liệu, bất thường, xung đột chính sách hoặc có tác động tài chính cần có owner và cơ chế xem xét.

Mục tiêu không phải tự động hóa càng nhiều càng tốt. Mục tiêu là kiểm tra một giả thuyết cụ thể, ví dụ:

> Nếu hệ thống tự phân loại các dòng đơn mua còn mở theo số lượng đã nhận, ngày giao dự kiến và trạng thái chặn, nhóm mua hàng sẽ giảm thời gian tổng hợp danh sách cần theo dõi mà vẫn giữ đúng các ngoại lệ cần người xử lý.

Một thử nghiệm tốt có phạm vi nhỏ, dữ liệu có thể kiểm tra lại, tiêu chí thành công xác định trước và cách quay lại thao tác thủ công nếu kết quả không đạt.

## 2. Chọn đúng bước công việc để tự động hóa

Không phải việc nào đang làm bằng Excel hoặc email cũng phù hợp để tự động hóa ngay. Hãy bắt đầu với một bước có **quy tắc ổn định, tần suất lặp, đầu vào có thể lấy được và kết quả có thể xác minh**.

### 2.1. Dấu hiệu của một ứng viên phù hợp

| Đặc điểm | Dấu hiệu phù hợp | Dấu hiệu cần thận trọng |
|---|---|---|
| Tần suất | Lặp theo giao dịch, theo ca hoặc mỗi ngày | Chỉ phát sinh hiếm khi hoặc theo từng trường hợp đặc biệt |
| Quy tắc | Có điều kiện rõ, ít cách hiểu | Phụ thuộc nhiều vào kinh nghiệm hoặc thương lượng |
| Đầu vào | Có cấu trúc, nguồn dữ liệu xác định | Dữ liệu phân tán, nhập tự do hoặc thiếu chủ sở hữu |
| Đầu ra | Có thể đối chiếu bằng số liệu/trạng thái | Kết quả là đánh giá chủ quan khó kiểm chứng |
| Rủi ro | Sai sót có thể phát hiện trước khi gây tác động | Sai sót có thể tự động tạo thanh toán, ghi sổ hoặc gửi thông báo hàng loạt |
| Ngoại lệ | Có thể nhận diện và chuyển người phụ trách | Ngoại lệ chiếm đa số hoặc chưa có quy trình xử lý |
| Khả năng hoàn tác | Có thể chạy ở chế độ chỉ đọc hoặc tạo bản nháp | Khó đảo giao dịch đã ghi nhận hoặc đã gửi ra ngoài |

### 2.2. Ví dụ các bước có thể thử

- Phân loại đơn mua còn mở thành quá hạn, sắp đến hạn, còn thời gian hoặc cần rà soát.
- Kiểm tra trường bắt buộc và mã tham chiếu trước khi nhập dữ liệu.
- Tổng hợp danh sách hóa đơn thiếu liên kết đơn mua/phiếu nhận.
- Tạo danh sách chứng từ chờ duyệt theo vai trò và tuổi tồn đọng.
- Phát hiện dòng dữ liệu trùng theo bộ khóa đã thống nhất.
- Tạo báo cáo đối soát số lượng giữa ERP và WMS.
- Nhắc người phụ trách về công việc đến hạn sau khi đã được phê duyệt quy tắc gửi.

Những việc như tự phê duyệt ngoại lệ, tự thay tài khoản ngân hàng nhà cung cấp, tự ghi sổ bút toán hoặc tự phát hành thanh toán có mức tác động cao hơn. Không nên dùng chúng làm thử nghiệm đầu tiên nếu chưa có kiểm soát, phân quyền, audit, kiểm thử và phê duyệt chuyên biệt.

### 2.3. Bảng chấm sơ bộ

Có thể chấm mỗi yếu tố từ 1 đến 5 để thảo luận, không dùng tổng điểm máy móc thay cho quyết định:

| Tiêu chí | Điểm thấp | Điểm cao |
|---|---|---|
| Quy tắc rõ ràng | Nhiều ngoại lệ chưa định nghĩa | Điều kiện và thứ tự xử lý rõ |
| Dữ liệu sẵn có | Thiếu trường, nhiều nguồn xung đột | Có nguồn tin cậy, định dạng ổn định |
| Tần suất lặp | Ít giao dịch | Nhiều giao dịch lặp đều |
| Khả năng kiểm chứng | Không có kết quả chuẩn để so | Có thể tạo bộ dữ liệu kỳ vọng và đối chiếu |
| Rủi ro nếu sai | Có tác động tài chính/không thể đảo | Đầu ra chỉ là gợi ý/danh sách có thể rà soát |
| Khả năng vận hành | Không có owner hoặc giám sát | Có owner, log, cảnh báo và phương án dự phòng |

Nếu quy tắc chưa rõ hoặc dữ liệu không đáng tin, hãy chuẩn hóa quy trình/dữ liệu trước. Tự động hóa một quy trình chưa thống nhất thường chỉ làm sai lệch xảy ra nhanh và trên phạm vi rộng hơn.

## 3. Phân biệt tự động hóa bước lặp với tự động hóa quyết định

Có thể chia mức độ tự động hóa theo quyền mà hệ thống được phép thực hiện:

| Mức | Hệ thống làm gì? | Ví dụ | Kiểm soát cần có |
|---|---|---|---|
| 1. Thu thập | Lấy dữ liệu từ nguồn được phép | Đọc danh sách đơn mua còn mở | Quyền đọc tối thiểu, nguồn và thời điểm snapshot |
| 2. Kiểm tra | Áp quy tắc để phát hiện thiếu/sai | Tìm dòng có số nhận lớn hơn số đặt | Bộ quy tắc có version, ghi lý do và kết quả |
| 3. Phân loại/đề xuất | Gán nhóm và tạo danh sách công việc | Phân loại đơn quá hạn/sắp đến hạn | Người dùng rà kết quả, xử lý ngoại lệ |
| 4. Chuẩn bị hành động | Tạo bản nháp hoặc tác vụ chờ duyệt | Soạn nội dung nhắc nhà cung cấp nhưng chưa gửi | Quyền tạo bản nháp, người phê duyệt trước khi thực hiện |
| 5. Thực hiện có điều kiện | Tự thực hiện hành động đã được ủy quyền | Gửi nhắc theo mẫu cho nhóm giao dịch đủ điều kiện | Giới hạn phạm vi, idempotency, audit, stop switch |
| 6. Quyết định/tác động trọng yếu | Tự duyệt, ghi sổ, thay quyền hoặc thanh toán | Phê duyệt hóa đơn/chi tiền | Cần đánh giá rủi ro, phê duyệt riêng, SoD và kiểm soát chuyên sâu |

Thử nghiệm trong bài tập trung vào mức **kiểm tra và phân loại**. Hệ thống tạo worklist để người mua xem xét. Kết quả được so sánh với cách làm thủ công trước khi cân nhắc tự động gửi thông báo hoặc thay đổi trạng thái chứng từ.

Đây là cách giữ phạm vi thử nghiệm có thể quan sát và sửa được. Một kết quả phân loại đúng chưa chứng minh hành động phía sau cũng nên được tự động hóa.

## 4. Mô tả bước thủ công trước khi tự động hóa

Trước khi thiết kế workflow, hãy quan sát người đang thực hiện công việc. Đừng chỉ hỏi họ “có mất nhiều thời gian không”; hãy ghi lại từng bước và quy tắc thực tế.

Một mô tả quy trình thủ công cần có:

1. **Sự kiện bắt đầu:** đầu ca, lịch hàng ngày, có đơn mới hay có thông báo từ hệ thống?
2. **Người thực hiện:** nhân viên mua hàng, kế toán, kho hoặc nhóm hỗ trợ?
3. **Nguồn dữ liệu:** màn hình ERP, báo cáo, file Excel, email hay API?
4. **Trường dữ liệu:** mã chứng từ, ngày đến hạn, số lượng đặt/nhận, trạng thái, nhà cung cấp.
5. **Quy tắc:** cách phân loại, ngưỡng và thứ tự ưu tiên.
6. **Ngoại lệ:** dữ liệu thiếu, số liệu bất thường, chứng từ bị chặn, giao dịch đang tranh chấp.
7. **Đầu ra:** bảng theo dõi, email, ticket, trạng thái hoặc quyết định.
8. **Bàn giao:** ai nhận kết quả, thời hạn xử lý và cách xác nhận đã hoàn thành?
9. **Bằng chứng:** file, log, chữ ký, mã ticket hoặc lịch sử xử lý.
10. **Thời gian/công sức:** thời gian thao tác, chờ dữ liệu, rà lỗi và sửa kết quả.

### 4.1. Vẽ luồng thủ công hiện tại

~~~mermaid
flowchart TD
    A["Đến thời điểm rà soát hằng ngày"] --> B["Nhân viên xuất danh sách đơn mua còn mở"]
    B --> C["Kiểm tra trạng thái và số lượng nhận"]
    C --> D["Tính số lượng còn lại"]
    D --> E["So sánh ngày giao dự kiến với ngày hiện tại"]
    E --> F["Phân loại quá hạn / sắp đến hạn / còn thời gian"]
    F --> G["Đưa dữ liệu thiếu hoặc bất thường vào danh sách rà soát"]
    G --> H["Nhân viên kiểm tra và giao việc theo dõi"]
    H --> I["Lưu kết quả và cập nhật công việc"]
~~~

Trong quy trình này, thao tác xuất, lọc, tính và phân loại có thể lặp đều. Tuy nhiên, người mua vẫn phải xử lý nhà cung cấp, xác nhận lý do trễ, điều chỉnh lịch giao và quyết định có cần leo thang hay không. Không gộp những quyết định đó vào cùng một rule đơn giản.

## 5. Định nghĩa quy tắc trước khi viết automation

Quy tắc cần có thứ tự ưu tiên. Nếu chỉ viết các điều kiện rời rạc, một dòng dữ liệu có thể đồng thời thuộc nhiều nhóm hoặc bị phân loại sai.

Ví dụ một quy tắc cho **dòng đơn mua còn mở**:

- Chỉ xét đơn đang hoạt động và không bị chặn.
- Nếu đơn đã hủy/đóng hoặc bị chặn theo chính sách, loại khỏi worklist thông thường và ghi rõ lý do loại.
- Nếu số lượng đã nhận lớn hơn số lượng đặt, chuyển **Cần rà soát** vì có bất thường dữ liệu/nghiệp vụ.
- Nếu số lượng còn lại bằng 0, phân loại **Đã nhận đủ**.
- Nếu còn số lượng nhưng thiếu ngày giao dự kiến, phân loại **Cần rà soát**.
- Nếu ngày giao dự kiến trước ngày chạy, phân loại **Quá hạn**.
- Nếu ngày giao dự kiến từ hôm nay đến hết ba ngày làm việc tiếp theo, phân loại **Sắp đến hạn**.
- Các dòng còn lại phân loại **Còn thời gian**.

Công thức:

\[
Q_{\text{còn}}=Q_{\text{đặt}}-Q_{\text{đã nhận hợp lệ}}
\]

Điều kiện “ba ngày làm việc” phải dùng lịch làm việc và ngày nghỉ đã được doanh nghiệp xác nhận. Không tính đơn giản ba ngày lịch nếu tổ chức nghỉ cuối tuần/ngày lễ.

### 5.1. Thứ tự xử lý quan trọng

Thứ tự ví dụ trên được chọn có chủ đích:

1. Trạng thái hủy/đóng/chặn được xét trước để không tạo công việc theo dõi sai.
2. Bất thường số lượng được phát hiện trước khi kết luận hoàn tất.
3. Dòng đã nhận đủ không cần ngày giao dự kiến để phân loại quá hạn.
4. Dòng còn hàng nhưng thiếu ngày giao cần người bổ sung dữ liệu.
5. Chỉ các dòng hợp lệ mới được so ngày để phân nhóm.

Nếu đổi thứ tự, ví dụ nhận 45 trong khi đặt 40, hệ thống có thể tính số còn âm rồi coi như đã nhận đủ. Điều đó che giấu bất thường thay vì chuyển sang rà soát.

### 5.2. Định nghĩa dữ liệu đầu vào

| Trường | Kiểu/ý nghĩa | Quy tắc kiểm tra |
|---|---|---|
| PO number | Số tham chiếu đơn mua | Không rỗng; liên kết được chứng từ nguồn |
| PO line ID | Định danh dòng đơn | Duy nhất trong phạm vi nguồn |
| Supplier ID | Nhà cung cấp | Có hiệu lực và tra cứu được |
| Ordered quantity | Số lượng đặt | Số dương, đúng UOM |
| Received quantity | Số đã nhận hợp lệ | Không âm; cùng UOM; có tham chiếu phiếu nhận |
| Due date | Ngày giao dự kiến | Ngày hợp lệ; timezone/ngày nghiệp vụ rõ |
| Document status | Trạng thái đơn | Phân biệt nháp, đang hoạt động, đóng, hủy |
| Block flag/reason | Cờ chặn và lý do | Nguồn đáng tin; có owner |
| Buyer/owner | Người phụ trách | Ánh xạ được sang người dùng/nhóm |
| Snapshot time | Thời điểm dữ liệu được lấy | Có timezone và mã lần chạy |

Nếu dữ liệu đến từ nhiều hệ thống, cần xác định hệ thống nào là nguồn sự thật cho số nhận, ngày giao và trạng thái. Không trộn dữ liệu từ hai snapshot khác thời điểm mà không ghi nhận.

## 6. Thiết kế thử nghiệm có đối chứng

So sánh thủ công và tự động chỉ có ý nghĩa nếu **hai cách dùng cùng dữ liệu, cùng quy tắc, cùng thời điểm tham chiếu và cùng phạm vi**.

### 6.1. Các thành phần của thử nghiệm

| Thành phần | Cần xác định |
|---|---|
| Giả thuyết | Tự động phân loại giảm thời gian tổng hợp mà không làm giảm độ chính xác. |
| Phạm vi | Một loại chứng từ, một nhóm người dùng, một quy trình và một khoảng thời gian. |
| Bộ dữ liệu | Snapshot có mã, thời điểm, số dòng và dữ liệu giả lập/được phép sử dụng. |
| Quy tắc chuẩn | Phiên bản rule được chủ nghiệp vụ xác nhận trước khi chạy. |
| Cách thủ công | Người xử lý làm theo quy trình hiện tại và ghi thời gian/kết quả. |
| Cách tự động | Chạy cùng snapshot bằng cùng rule; chỉ tạo output/worklist. |
| Người xác nhận | Chủ quy trình hoặc key user độc lập rà kết quả. |
| Chỉ số | Độ khớp, lỗi, ngoại lệ, thời gian, công sức rà soát. |
| Điều kiện dừng | Sai phân loại nghiêm trọng, dữ liệu nhạy cảm lộ, output ngoài phạm vi hoặc tác động hệ thống. |

### 6.2. Tránh thiên lệch khi so sánh

- Không cho người làm thủ công xem output tự động trước khi hoàn thành kết quả thủ công.
- Không để người viết rule tự xác nhận toàn bộ kết quả của chính rule đó mà thiếu rà soát độc lập.
- Không dùng snapshot khác thời điểm cho hai cách.
- Không sửa rule sau khi thấy kết quả mà không tăng version và chạy lại toàn bộ bộ test.
- Ghi nhận trường hợp con người dùng thông tin ngoài dữ liệu hệ thống; nếu đó là thông tin cần thiết, phải xem cách đưa vào quy trình hoặc giữ bước đánh giá thủ công.
- Phân biệt lỗi do dữ liệu nguồn với lỗi do thuật toán; cả hai đều cần được ghi lại.

### 6.3. Cách làm thử an toàn

Ở giai đoạn đầu:

1. Xuất snapshot dữ liệu được phép dùng từ UAT hoặc dữ liệu giả lập.
2. Lưu snapshot ID, ngày chạy, timezone, bộ rule version và số dòng.
3. Cho nhân viên xử lý thủ công và ghi kết quả.
4. Chạy automation ở chế độ **read-only/dry-run**, không sửa chứng từ hoặc gửi thông báo.
5. So sánh output theo từng dòng.
6. Người nghiệp vụ rà các trường hợp sai khác và ngoại lệ.
7. Chỉ sau khi đạt tiêu chí mới đề xuất bước tiếp theo có phạm vi và quyền riêng.

## 7. Tình huống thực hành: phân loại đơn mua còn mở

**Bối cảnh giả định:** Bộ phận mua hàng của Công ty Minh An mỗi ngày rà soát các dòng đơn mua còn mở để xác định dòng nào đã nhận đủ, quá hạn, sắp đến hạn hoặc cần bổ sung dữ liệu.

Ngày chạy thử là **15/12/2026**. Lịch làm việc là thứ Hai đến thứ Sáu, không có ngày nghỉ đặc biệt trong khoảng kiểm tra. Quy tắc “sắp đến hạn” áp dụng cho ngày giao từ ngày chạy đến hết **ba ngày làm việc tiếp theo**, tính cả ngày chạy nếu ngày giao rơi vào ngày đó.

Dữ liệu được tạo giả lập, không đại diện dữ liệu của doanh nghiệp thật:

| PO line | Trạng thái | Số đặt | Đã nhận | Ngày giao dự kiến | Cờ chặn |
|---|---|---:|---:|---|---|
| PO-101-1 | Đang hoạt động | 100 | 100 | 10/12/2026 | Không |
| PO-102-1 | Đang hoạt động | 100 | 60 | 14/12/2026 | Không |
| PO-103-1 | Đang hoạt động | 50 | 0 | 16/12/2026 | Không |
| PO-104-1 | Đang hoạt động | 80 | 20 | 22/12/2026 | Không |
| PO-105-1 | Đã hủy | 50 | 0 | 14/12/2026 | Không |
| PO-106-1 | Đang hoạt động | 40 | 10 | Thiếu | Không |
| PO-107-1 | Đang hoạt động | 40 | 45 | 18/12/2026 | Không |
| PO-108-1 | Đang hoạt động | 20 | 0 | 14/12/2026 | Có |

### 7.1. Đầu ra kỳ vọng

Áp dụng đúng thứ tự quy tắc:

| PO line | Số còn lại | Phân loại kỳ vọng | Lý do |
|---|---:|---|---|
| PO-101-1 | 0 | Đã nhận đủ | Số đã nhận bằng số đặt |
| PO-102-1 | 40 | Quá hạn | Còn hàng và ngày giao trước 15/12 |
| PO-103-1 | 50 | Sắp đến hạn | Ngày giao 16/12 nằm trong 3 ngày làm việc tiếp theo |
| PO-104-1 | 60 | Còn thời gian | Ngày giao 22/12 nằm ngoài cửa sổ 3 ngày làm việc |
| PO-105-1 | — | Loại khỏi worklist | Đơn đã hủy |
| PO-106-1 | 30 | Cần rà soát | Còn hàng nhưng thiếu ngày giao |
| PO-107-1 | -5 | Cần rà soát | Số nhận lớn hơn số đặt |
| PO-108-1 | — | Loại khỏi worklist | Đơn đang bị chặn |

Kết quả tổng hợp:

- Đã nhận đủ: **1 dòng**.
- Quá hạn: **1 dòng**.
- Sắp đến hạn: **1 dòng**.
- Còn thời gian: **1 dòng**.
- Cần rà soát: **2 dòng**.
- Loại khỏi worklist: **2 dòng**, kèm lý do hủy/chặn.

Không gộp “loại khỏi worklist” với “đã nhận đủ”. Hai nhóm có ý nghĩa khác nhau: một nhóm không cần theo dõi do trạng thái loại trừ; nhóm còn lại đã hoàn tất số lượng theo dữ liệu nguồn.

### 7.2. Đầu ra automation cần có

Một worklist tối thiểu nên gồm:

- Snapshot ID và thời điểm chạy.
- PO number, PO line ID, supplier, buyer/owner.
- Số lượng đặt, đã nhận hợp lệ, còn lại và UOM.
- Ngày giao dự kiến, số ngày làm việc đến hạn.
- Phân loại và mã lý do.
- Trạng thái chứng từ/cờ chặn.
- Rule version và automation run ID.
- Liên kết tới chứng từ nguồn hoặc cách tra cứu được kiểm soát.

Automation không nên chỉ trả về chữ “Quá hạn”. Người dùng cần biết **vì sao** dòng đó được phân loại và có thể truy ngược về dữ liệu nguồn.

## 8. So sánh kết quả thủ công và tự động

Một bảng đối chiếu nên giữ kết quả của từng cách theo cùng khóa dòng:

| PO line | Kết quả thủ công | Kết quả tự động | Kết luận đối chiếu |
|---|---|---|---|
| PO-101-1 | Đã nhận đủ | Đã nhận đủ | Khớp |
| PO-102-1 | Quá hạn | Quá hạn | Khớp |
| PO-103-1 | Sắp đến hạn | Sắp đến hạn | Khớp |
| PO-104-1 | Còn thời gian | Còn thời gian | Khớp |
| PO-105-1 | Loại do hủy | Loại do hủy | Khớp |
| PO-106-1 | Cần rà soát | Cần rà soát | Khớp |
| PO-107-1 | Cần rà soát | Cần rà soát | Khớp |
| PO-108-1 | Loại do chặn | Loại do chặn | Khớp |

Bảng trên là **đầu ra kỳ vọng để kiểm tra bộ dữ liệu mẫu**, không phải kết quả đo của một sản phẩm ERP cụ thể. Khi chạy thử thật, thay bằng kết quả quan sát được và lưu sai khác.

### 8.1. Đo độ chính xác

Với 8 dòng trong bộ dữ liệu, nếu cả 8 dòng được phân loại đúng:

\[
Accuracy=\frac{8}{8}\times100\%=100\%
\]

Tỷ lệ khớp tổng thể không đủ để đánh giá mọi loại lỗi. Cần kiểm tra riêng:

- **False negative:** dòng quá hạn nhưng bị phân loại thành còn thời gian/được bỏ qua.
- **False positive:** dòng không quá hạn nhưng bị đưa vào nhóm quá hạn.
- **Exception detection:** dữ liệu thiếu hoặc bất thường có được đưa vào rà soát không?
- **Exclusion correctness:** chứng từ đã hủy/chặn có bị đưa nhầm vào worklist không?
- **Reason correctness:** mã lý do có giải thích đúng kết quả không?

Với quy tắc nhắc quá hạn, false negative có thể làm bỏ sót nhà cung cấp cần theo dõi; false positive có thể khiến nhân viên mất thời gian điều tra. Mức chấp nhận phải được chủ quy trình duyệt theo tác động, không chỉ dựa trên accuracy trung bình.

### 8.2. Đo thời gian và công sức

Ghi riêng:

- Thời gian lấy dữ liệu.
- Thời gian thực hiện phân loại.
- Thời gian rà soát và sửa kết quả.
- Thời gian xử lý ngoại lệ.
- Thời gian bảo trì rule và hỗ trợ lỗi automation.
- Thời gian chờ hệ thống hoặc chờ người duyệt.

Ví dụ minh họa cho một lần chạy 8 dòng:

| Cách làm | Thời gian phân loại | Thời gian rà soát | Tổng thời gian |
|---|---:|---:|---:|
| Thủ công | 5 phút 20 giây | Đã nằm trong thời gian xử lý | 5 phút 20 giây |
| Tự động | 8 giây | 1 phút 40 giây | 1 phút 48 giây |

Nếu đo thực tế được đúng như ví dụ:

\[
T_{\text{thủ công}}=320\text{ giây}
\]

\[
T_{\text{tự động}}=8+100=108\text{ giây}
\]

\[
Mức\ giảm=\frac{320-108}{320}\times100\%=66,25\%
\]

Các số thời gian này **chỉ minh họa cách tính**, không phải benchmark. Khi đo thật, cần dùng nhiều lần chạy và bộ dữ liệu đủ đại diện; không dùng một lần chạy nhỏ để kết luận tiết kiệm 66,25% trong toàn doanh nghiệp.

### 8.3. Đánh giá chất lượng ngoài thời gian

Automation có thể nhanh hơn nhưng vẫn không có lợi nếu:

- Tạo quá nhiều ngoại lệ giả.
- Không giải thích lý do phân loại.
- Dữ liệu nguồn cũ hoặc không đồng bộ.
- Người dùng phải sửa thủ công nhiều hơn.
- Không có cách xử lý khi job lỗi.
- Không lưu được phiên bản rule và snapshot.
- Tạo phụ thuộc vào một tài khoản hoặc người quản trị duy nhất.

Hãy đánh giá **tổng công sức từ đầu đến cuối**, bao gồm vận hành, rà soát và sửa lỗi, không chỉ thời gian máy chạy.

## 9. Thiết kế workflow automation

Một workflow cơ bản có thể gồm:

~~~mermaid
flowchart TD
    A["Lịch chạy / người dùng khởi chạy"] --> B["Đọc snapshot đơn mua còn mở"]
    B --> C{"Nguồn dữ liệu và schema hợp lệ?"}
    C -- "Không" --> X["Dừng lần chạy, ghi lỗi và báo owner"]
    C -- "Có" --> D["Chuẩn hóa ngày, UOM và trạng thái"]
    D --> E["Áp rule theo thứ tự ưu tiên"]
    E --> F{"Dữ liệu bất thường/thiếu?"}
    F -- "Có" --> G["Gắn Cần rà soát + mã lý do"]
    F -- "Không" --> H["Phân loại theo số còn và ngày giao"]
    G --> I["Tạo worklist có run ID"]
    H --> I
    I --> J["Đối chiếu số dòng và lưu kết quả"]
    J --> K["Người mua rà worklist"]
    K --> L["Xác nhận / giao việc theo dõi"]
    L --> M["Lưu kết quả xử lý và phản hồi"]
~~~

### 9.1. Các thành phần workflow

1. **Trigger:** lịch chạy, sự kiện có dữ liệu mới hoặc người dùng chủ động.
2. **Data connector:** lấy đúng tập dữ liệu theo quyền và phạm vi.
3. **Validation:** kiểm tra schema, trường bắt buộc, kiểu dữ liệu và thời điểm snapshot.
4. **Normalization:** chuẩn hóa timezone, ngày làm việc, đơn vị tính và trạng thái.
5. **Rule engine:** áp dụng quy tắc có version, thứ tự và lý do.
6. **Exception handler:** đưa dữ liệu không đủ điều kiện vào nhóm rà soát; không tự đoán.
7. **Output writer:** tạo worklist/bản nháp với run ID và khóa chống trùng.
8. **Human review:** người phụ trách xác nhận hoặc sửa theo quyền.
9. **Audit/monitoring:** lưu log, lỗi, số dòng, thời gian và kết quả xử lý.
10. **Recovery:** cho phép chạy lại an toàn hoặc quay về quy trình thủ công.

### 9.2. Chọn cách triển khai phù hợp

Tùy ERP và kiến trúc, có thể dùng:

- Workflow/rule engine có sẵn trong ERP.
- Scheduled job hoặc background worker.
- API tích hợp với dịch vụ tự động hóa.
- Báo cáo/query có kiểm soát và tác vụ tạo worklist.
- Công cụ RPA khi hệ thống không có API phù hợp, nhưng cần cân nhắc độ mong manh của thao tác giao diện.

Ưu tiên giao diện/API được nhà sản xuất hỗ trợ, có thể quản lý phiên bản và kiểm thử. RPA dựa vào vị trí nút hoặc cấu trúc màn hình có thể hỏng khi giao diện đổi; nếu dùng, cần giám sát thay đổi UI, xác thực kết quả và có người xử lý khi selector không còn đúng.

Không chọn công nghệ trước khi chốt quy tắc và nguồn dữ liệu. Cùng một bước có thể làm bằng báo cáo, workflow hoặc API; lựa chọn phải phù hợp năng lực ERP, quyền, chi phí vận hành và yêu cầu hỗ trợ.

## 10. Xử lý dữ liệu thiếu, sai và ngoại lệ

Không tự động gán kết quả khi thiếu dữ liệu quan trọng. Một automation đáng tin phải biết **khi nào không nên kết luận**.

| Tình huống | Xử lý khuyến nghị | Lý do |
|---|---|---|
| Thiếu ngày giao dự kiến nhưng còn số lượng | Cần rà soát | Không thể xác định quá hạn/sắp đến hạn |
| Số nhận lớn hơn số đặt | Cần rà soát, ghi chênh lệch | Có thể do nhận vượt, UOM hoặc dữ liệu sai |
| Số nhận âm | Lỗi dữ liệu, dừng dòng hoặc lần chạy theo mức ảnh hưởng | Không phù hợp quy tắc số lượng |
| Đơn đã hủy/đóng | Loại khỏi worklist với lý do | Không tạo việc theo dõi giao hàng thông thường |
| Đơn bị chặn | Loại hoặc đưa vào queue riêng theo chính sách | Không nhầm trạng thái chặn với đơn bình thường |
| Không tìm thấy nhà cung cấp/owner | Cần rà soát | Không biết ai xử lý hoặc thông tin nguồn không nhất quán |
| Ngày giao không hợp lệ | Cần rà soát hoặc lỗi dữ liệu | Không thể so lịch một cách đáng tin |
| Dữ liệu nguồn cập nhật giữa lần chạy | Gắn snapshot và thời điểm; xử lý ở lần kế tiếp hoặc chạy lại theo quy tắc | Tránh kết quả dùng các trạng thái không cùng thời điểm |
| Connector timeout | Ghi run lỗi, không tạo output thiếu một phần mà không đánh dấu | Tránh worklist bị hiểu nhầm là đầy đủ |

### 10.1. Không nuốt lỗi

Nếu job đọc được 900 trong 1.000 dòng rồi lỗi, không nên tạo worklist như thể đã xử lý đủ. Có thể:

- Đánh dấu run là **FAILED/PARTIAL**.
- Ghi số dòng đọc, số dòng xử lý, số dòng lỗi và nguyên nhân.
- Lưu phần kết quả tạm với trạng thái chưa phát hành cho người dùng.
- Chạy lại theo snapshot/partition có kiểm soát.
- Chỉ công bố worklist khi điều kiện completeness đạt.

Nếu nghiệp vụ cho phép xử lý một phần, phải hiển thị rõ phần nào đã hoàn tất, phần nào còn thiếu và ai chịu trách nhiệm. Không giấu trạng thái partial.

## 11. Kiểm soát quyền, tính lặp lại và tính nhất quán

Một workflow tự động có thể chạy theo lịch hoặc được nhiều người khởi chạy. Cần bảo đảm không tạo kết quả trùng, không vượt phạm vi và không dùng quyền rộng không cần thiết.

### 11.1. Quyền tối thiểu

- Tài khoản automation chỉ đọc đúng bảng/API/trường cần thiết.
- Chỉ ghi vào vùng worklist hoặc bảng kết quả được phép.
- Không cấp quyền duyệt, ghi sổ, thanh toán hoặc thay đổi dữ liệu chủ nếu bước thử không cần.
- Secret được lấy từ vault/secret manager; không lưu trong script, file cấu hình công khai hoặc log.
- Có owner kỹ thuật và owner nghiệp vụ; tài khoản service có quy trình rotation/revocation.

### 11.2. Idempotency và chạy lại

Nếu cùng một snapshot và cùng rule version được chạy lại, hệ thống không nên tạo hai worklist hoặc hai tác vụ trùng ngoài ý muốn.

Có thể dùng khóa kết hợp:

\[
RunKey=SnapshotID+RuleVersion+Scope
\]

Mỗi lần chạy có run_id, thời điểm và trạng thái. Nếu cùng RunKey đã hoàn tất, lần chạy lại có thể trả về kết quả đã có hoặc tạo một revision được ghi rõ, tùy chính sách.

Không dùng một khóa cố định cho mọi ngày vì dữ liệu có thể thay đổi. Snapshot mới phải được phân biệt. Nếu output tạo task trong hệ thống công việc, cần khóa idempotency theo đối tượng và kỳ xử lý để tránh giao cùng một việc nhiều lần.

### 11.3. Xử lý dữ liệu thay đổi trong khi chạy

Có thể dùng snapshot nhất quán, transaction read snapshot hoặc watermark theo khả năng nền tảng. Cần xác định:

- Thời điểm chốt dữ liệu.
- Bản ghi cập nhật sau thời điểm đó được xử lý ở lần chạy nào.
- Nếu đơn đã nhận thêm hàng giữa lúc chạy và lúc người dùng mở worklist, cách hiển thị dữ liệu mới.
- Khi người dùng sửa worklist, kết quả gốc và kết quả đã xác nhận được lưu riêng hay không.

Không ghi đè kết quả đã được người dùng xác nhận mà không lưu lịch sử và lý do.

## 12. Thiết kế phép so sánh thủ công và tự động

Để tránh chỉ báo cáo “máy chạy nhanh hơn”, cần một protocol đo thống nhất.

### 12.1. Quy trình thử từng bước

1. Chọn khoảng thời gian và snapshot có dữ liệu đại diện.
2. Khóa rule version và tiêu chí chấp nhận trước khi chạy.
3. Chọn người xử lý thủ công có hiểu quy trình; ghi thời gian bắt đầu/kết thúc.
4. Lưu kết quả thủ công theo PO line ID và mã lý do.
5. Chạy automation trên đúng snapshot, không tác động giao dịch.
6. Ghép kết quả bằng khóa PO line ID.
7. So sánh từng trường: phân loại, số còn lại, ngày đến hạn, lý do, trạng thái loại trừ.
8. Phân tích từng sai khác và phân loại nguyên nhân.
9. Đo thời gian rà soát và sửa output tự động.
10. Lặp lại trên nhiều snapshot/ca cao điểm và có người xác nhận độc lập.

### 12.2. Bảng đối chiếu sai khác

| PO line | Thủ công | Tự động | Loại sai khác | Nguyên nhân | Hành động |
|---|---|---|---|---|---|
| PO-201-1 | Quá hạn | Còn thời gian | False negative | Automation dùng ngày UTC thay vì ngày nghiệp vụ | Sửa timezone và test biên |
| PO-202-1 | Cần rà soát | Quá hạn | False positive | Ngày giao bị thiếu nhưng parser mặc định thành ngày 01/01 | Đưa dữ liệu thiếu vào exception |
| PO-203-1 | Loại do hủy | Quá hạn | Sai thứ tự rule | Rule ngày chạy trước rule trạng thái hủy | Sửa precedence |
| PO-204-1 | Sắp đến hạn | Sắp đến hạn | Khớp | — | Không cần hành động |

Ví dụ bảng trên minh họa các loại sai khác có thể xảy ra; không phải dữ liệu đo thực tế. Mỗi sai khác cần giữ input, rule version, output và quyết định sửa để tái hiện được.

### 12.3. Các chỉ số nên báo cáo

| Chỉ số | Cách tính/ý nghĩa |
|---|---|
| Exact match rate | Số dòng có kết quả và lý do khớp / tổng dòng được so sánh |
| False negative rate | Số dòng đáng lẽ phải cảnh báo nhưng automation bỏ sót / tổng dòng cần cảnh báo |
| False positive rate | Số dòng bị cảnh báo nhầm / tổng dòng automation cảnh báo |
| Exception capture rate | Số ngoại lệ được nhận diện đúng / tổng ngoại lệ trong bộ dữ liệu chuẩn |
| Processing time | Thời gian từ bắt đầu xử lý đến khi có output hoàn chỉnh |
| Review effort | Thời gian người dùng kiểm tra, sửa và xác nhận output |
| Rework rate | Tỷ lệ dòng cần chỉnh sau automation |
| Failure/partial rate | Tỷ lệ lần chạy lỗi hoặc chỉ hoàn tất một phần |
| Cost per run | Chi phí vận hành, tài nguyên và thời gian người dùng cho mỗi lần chạy |

Cần định nghĩa mẫu số và phạm vi từng chỉ số. Nếu chỉ tính accuracy trên các dòng được automation xử lý mà bỏ các dòng bị loại, kết quả có thể bị thổi phồng.

## 13. Tiêu chí chấp nhận cho thử nghiệm

Trước khi chạy, chủ quy trình và đội triển khai nên phê duyệt tiêu chí. Ví dụ cho bài phân loại đơn mua:

- Tất cả dòng đầu vào thuộc snapshot có thể truy vết bằng PO line ID.
- Rule version, ngày chạy, timezone và lịch ngày làm việc được ghi nhận.
- Các dòng hủy/chặn không xuất hiện trong worklist theo dõi thông thường, nhưng lý do loại được lưu.
- Dòng nhận lớn hơn đặt và dòng thiếu ngày giao được đưa vào nhóm cần rà soát.
- Số còn lại được tính đúng theo UOM và số nhận hợp lệ.
- Phân loại ngày đến hạn đúng theo lịch làm việc đã duyệt.
- Output không tạo thay đổi lên chứng từ gốc và không gửi thông báo tự động trong giai đoạn thử.
- Cùng snapshot + rule version không tạo output/tác vụ trùng khi chạy lại.
- Mọi lần chạy lỗi/partial được đánh dấu rõ và có owner xử lý.
- Kết quả được so sánh với cách thủ công, sai khác được giải thích và chủ quy trình ký xác nhận.

Có thể đặt ngưỡng định lượng, ví dụ exact match 100% trên bộ test chuẩn và không có false negative ở nhóm quá hạn. Đây là **ngưỡng minh họa cần được chủ quy trình phê duyệt**; mức phù hợp phụ thuộc mức rủi ro và bản chất công việc.

## 14. Đánh giá lợi ích và chi phí

Lợi ích không chỉ là thời gian máy chạy. Cần tính tổng chi phí của quy trình trước và sau tự động hóa.

### 14.1. Công thức tham khảo

\[
T_{\text{tiết kiệm}}=T_{\text{thủ công}}-(T_{\text{máy}}+T_{\text{rà soát}}+T_{\text{xử lý lỗi}})
\]

\[
Saving\ Rate=\frac{T_{\text{tiết kiệm}}}{T_{\text{thủ công}}}\times100\%
\]

Nếu có chi phí triển khai và vận hành:

\[
Net\ Benefit=Benefit_{\text{định lượng}}-Cost_{\text{build}}-Cost_{\text{run}}-Cost_{\text{support}}
\]

Cần tính trên kỳ đo đủ dài và số lần chạy thực tế. Một workflow tiết kiệm 3 phút mỗi ngày nhưng tốn nhiều tuần xây dựng, vận hành và bảo trì có thể không đáng đầu tư. Ngược lại, một bước mất ít thời gian nhưng có tỷ lệ sai cao hoặc ảnh hưởng kiểm soát có thể mang lại giá trị lớn nếu tự động hóa giúp phát hiện sai lệch sớm.

### 14.2. Ví dụ phân tích chi phí

Giả sử công việc được thực hiện 22 ngày/tháng, mỗi ngày xử lý 120 dòng. Nếu mỗi ngày tiết kiệm được 12 phút sau khi đã tính thời gian rà soát:

\[
12\times22=264\text{ phút/tháng}=4,4\text{ giờ/tháng}
\]

Đây là tiết kiệm thời gian của **một nhóm/người theo giả định**, không phải giá trị tiền ngay lập tức. Để quy đổi thành chi phí, cần biết số người tham gia, chi phí lao động, mức sử dụng thời gian tiết kiệm và chi phí vận hành automation.

## 15. Triển khai thử theo từng giai đoạn

### Giai đoạn 1 – Quan sát và chuẩn hóa

- Ghi quy trình thủ công và đo baseline.
- Chốt định nghĩa trường dữ liệu và nguồn sự thật.
- Loại bỏ bước không cần thiết hoặc chuẩn hóa thao tác.
- Xác nhận rule với chủ quy trình.
- Chuẩn bị bộ dữ liệu chuẩn gồm đường đi bình thường và ngoại lệ.

**Điều kiện hoàn thành:** người nghiệp vụ và người thiết kế cùng hiểu một quy tắc, không còn tranh luận về ý nghĩa đầu vào/đầu ra.

### Giai đoạn 2 – Chạy shadow/dry-run

- Automation chỉ đọc dữ liệu và tạo kết quả riêng.
- Không cập nhật chứng từ, không gửi email/tác vụ ra ngoài.
- Chạy song song với xử lý thủ công trên cùng snapshot.
- So sánh từng dòng, ghi sai khác và điều chỉnh rule có version.
- Lặp lại qua nhiều ngày và mức tải.

**Điều kiện hoàn thành:** độ chính xác, xử lý ngoại lệ, log, quyền và khả năng chạy lại đạt tiêu chí đã duyệt.

### Giai đoạn 3 – Hỗ trợ người dùng

- Tạo worklist có lý do và link tới chứng từ.
- Người dùng xác nhận/sửa kết quả.
- Lưu ai xác nhận, thời gian, thay đổi và lý do.
- Theo dõi thời gian rà soát và mức tin cậy của người dùng.
- Có nút dừng automation và quy trình thủ công thay thế.

**Điều kiện hoàn thành:** người dùng có thể xử lý toàn bộ trường hợp mà không mất khả năng kiểm soát hoặc truy vết.

### Giai đoạn 4 – Tự động thực hiện phạm vi thấp rủi ro (nếu được duyệt)

Chỉ cân nhắc sau khi thử nghiệm đạt và có phê duyệt riêng. Có thể bắt đầu bằng hành động dễ đảo ngược, như tạo task nội bộ hoặc gửi nhắc theo mẫu cho một nhóm nhỏ. Cần:

- Giới hạn loại chứng từ, đơn vị và số lượng mỗi lần.
- Xác định người duyệt hoặc điều kiện gửi.
- Dùng idempotency để không tạo task/thông báo trùng.
- Ghi audit, cảnh báo và cơ chế dừng khẩn cấp.
- Theo dõi kết quả và so sánh với baseline.
- Có phương án quay lại xử lý thủ công.

Không tự động mở rộng sang duyệt, ghi sổ, thanh toán hoặc thay đổi dữ liệu chủ chỉ vì bước phân loại trước đó chạy đúng.

## 16. Vận hành, giám sát và xử lý sự cố

Một automation đưa vào vận hành cần có chủ sở hữu và lịch kiểm tra giống một thành phần của quy trình ERP.

| Tín hiệu | Ý nghĩa | Hành động |
|---|---|---|
| Không có run đúng lịch | Trigger/scheduler hoặc credential lỗi | Kiểm tra lịch, quyền, connector và báo owner |
| Số dòng output giảm bất thường | Nguồn dữ liệu lỗi hoặc filter thay đổi | Dừng công bố, đối chiếu snapshot và điều tra |
| Exception rate tăng đột biến | Dữ liệu nguồn hoặc chính sách thay đổi | Rà nguyên nhân, cập nhật rule sau phê duyệt |
| False negative xuất hiện | Có thể bỏ sót giao dịch cần xử lý | Tạm dừng tự động hành động, rà lại toàn bộ phạm vi bị ảnh hưởng |
| Queue/backlog tăng | Job xử lý chậm hoặc upstream gửi quá nhanh | Kiểm tra throughput, retry và giới hạn tải |
| Output trùng | Idempotency hoặc khóa run chưa đúng | Dừng tạo tác vụ mới, đối soát và loại trùng có kiểm soát |
| Rule version không khớp | Đang chạy logic không được phê duyệt | Dừng run, khôi phục version đã duyệt và kiểm tra kết quả |
| Owner không nhận cảnh báo | Kênh thông báo/nhân sự thay đổi | Cập nhật người nhận và thử cảnh báo |

### 16.1. Nhật ký mỗi lần chạy

Nên lưu:

- Run ID, Snapshot ID, Rule Version.
- Thời điểm bắt đầu/kết thúc và timezone.
- Nguồn dữ liệu, phạm vi, số dòng đọc.
- Số dòng theo từng phân loại, số lỗi và số bị loại.
- Kết quả kiểm tra schema/completeness.
- Người hoặc service account chạy.
- Thời gian xử lý và tài nguyên nếu cần.
- Mã lỗi, retry, partial status và owner.
- Người rà soát, kết quả xác nhận và thay đổi thủ công.

Log không nên chứa password, token, dữ liệu cá nhân hoặc nội dung nhạy cảm không cần thiết. Chỉ ghi trường cần thiết để truy vết.

### 16.2. Quy trình dừng và quay lại thủ công

Khi phát hiện sai lệch nghiêm trọng:

1. Tạm dừng trigger hoặc vô hiệu hóa bước tự động theo quyền được duyệt.
2. Giữ nguyên log, snapshot, rule version và output để điều tra.
3. Xác định các lần chạy và chứng từ bị ảnh hưởng.
4. Thông báo owner nghiệp vụ và IT theo quy trình incident.
5. Chuyển người dùng về danh sách thủ công/báo cáo chuẩn đã xác nhận.
6. Đối soát những tác vụ đã tạo hoặc thông báo đã gửi.
7. Sửa rule hoặc dữ liệu, chạy lại trên bộ test.
8. Chỉ bật lại sau khi người có thẩm quyền chấp nhận bằng chứng.

Phương án thủ công phải được chuẩn bị trước khi go-live automation, không đợi sự cố mới tìm cách làm thay thế.

## 17. Những lỗi thường gặp khi thử tự động hóa

**Lỗi 1: Chọn công việc chỉ vì làm bằng Excel.** Có thể bước Excel chứa nhiều quyết định không được ghi thành quy tắc. Phải quan sát và chuẩn hóa trước.

**Lỗi 2: Tự động hóa toàn quy trình ngay lần đầu.** Khó xác định lỗi đến từ dữ liệu, rule hay hành động. Bắt đầu bằng một bước đọc/phân loại có thể đối chiếu.

**Lỗi 3: Không có baseline thủ công.** Không thể chứng minh automation tốt hơn nếu không đo cách làm hiện tại bằng cùng phạm vi.

**Lỗi 4: Dùng dữ liệu khác nhau để so sánh.** Kết quả lệch có thể do snapshot khác thời điểm, không phải do rule. Khóa snapshot và run time.

**Lỗi 5: Không định nghĩa thứ tự rule.** Một dòng vừa bị chặn vừa quá hạn có thể được phân loại không nhất quán. Viết precedence rõ ràng.

**Lỗi 6: Ép dữ liệu thiếu thành giá trị mặc định.** Ngày rỗng bị đổi thành ngày mặc định có thể tạo false positive/negative. Chuyển vào exception.

**Lỗi 7: Chỉ đo tốc độ của máy.** Nếu người dùng phải rà và sửa nhiều, tổng công sức có thể tăng. Đo cả review và rework.

**Lỗi 8: Không có idempotency.** Job retry có thể tạo task hoặc thông báo trùng. Thiết kế run key và khóa đối tượng.

**Lỗi 9: Cấp quyền quá rộng cho tài khoản automation.** Một workflow phân loại không cần quyền ghi sổ hoặc thanh toán. Cấp đúng quyền tối thiểu.

**Lỗi 10: Không có người sở hữu ngoại lệ.** Danh sách “Cần rà soát” không ai nhận sẽ trở thành một queue mới bị bỏ quên.

**Lỗi 11: Đổi rule mà không tăng version.** Không thể giải thích vì sao kết quả hôm qua và hôm nay khác nhau. Lưu lịch sử và test lại.

**Lỗi 12: Coi pilot thành công là đủ để triển khai toàn bộ.** Cần thử dữ liệu lớn hơn, peak, nhiều chi nhánh, quyền thật và điều kiện vận hành trước khi mở rộng.

## 18. Bài tập thực hành: đánh giá thử nghiệm tự động phân loại đơn mua

### Đề bài

Một nhóm mua hàng thử nghiệm automation với 100 dòng đơn mua còn mở trong cùng một snapshot. Kết quả rà soát độc lập cho thấy:

- 40 dòng được phân loại đúng.
- 3 dòng quá hạn bị bỏ sót và được automation xếp vào nhóm còn thời gian.
- 2 dòng chưa đến hạn bị xếp nhầm vào nhóm quá hạn.
- 5 dòng có dữ liệu thiếu được chuyển đúng sang nhóm cần rà soát.
- 50 dòng còn lại được phân loại đúng theo quy tắc đã duyệt.

Thời gian đo:

- Cách thủ công: **42 phút** cho toàn bộ 100 dòng.
- Automation: **18 giây** để chạy, sau đó người dùng mất **9 phút** rà soát và sửa.
- Chưa tính chi phí phát triển, bảo trì và hỗ trợ automation.

**Yêu cầu:**

1. Tính exact match rate trên 100 dòng.
2. Xác định số false negative và false positive ở nhóm quá hạn.
3. Tính tổng thời gian cách tự động và tỷ lệ giảm thời gian so với thủ công.
4. Đề xuất ít nhất ba nguyên nhân có thể gây sai phân loại và cách kiểm tra.
5. Đưa ra quyết định tiếp tục, điều chỉnh hay dừng; nêu điều kiện trước khi thử lại.
6. Nêu những chỉ số và bằng chứng cần lưu trong báo cáo pilot.

### Tự đối chiếu

- Số dòng phân loại đúng: 40 + 50 = 90.
- Exact match rate:

\[
\frac{90}{100}\times100\%=90\%
\]

- False negative ở nhóm quá hạn: **3 dòng**.
- False positive ở nhóm quá hạn: **2 dòng**.
- Tổng thời gian automation:

\[
18\text{ giây}+9\text{ phút}=9\text{ phút }18\text{ giây}
\]

Đổi ra giây:

\[
9\times60+18=558\text{ giây}
\]

Thời gian thủ công:

\[
42\times60=2.520\text{ giây}
\]

Tỷ lệ giảm thời gian:

\[
\frac{2.520-558}{2.520}\times100\%\approx77,86\%
\]

Automation tiết kiệm thời gian trong ví dụ, nhưng **90% exact match và ba false negative quá hạn** có thể chưa đạt tiêu chí chấp nhận. Không được kết luận triển khai production chỉ vì thời gian giảm 77,86%.

Nguyên nhân cần điều tra có thể gồm:

- Dùng ngày UTC thay vì ngày nghiệp vụ/timezone của công ty.
- Không dùng lịch ngày làm việc và ngày nghỉ đã duyệt.
- Rule precedence sai, ví dụ kiểm tra due date trước trạng thái hủy/chặn.
- Ngày giao thiếu bị thay bằng giá trị mặc định.
- Số nhận và số đặt dùng khác UOM hoặc lấy snapshot không cùng thời điểm.
- Trạng thái đơn ở nguồn chưa đồng bộ với ERP tại thời điểm chạy.

Quyết định phù hợp là **điều chỉnh và chạy lại shadow test**. Trước khi thử lại: xác nhận nguồn dữ liệu, timezone/calendar, precedence, bộ dữ liệu chuẩn, test biên và cách tính chỉ số; lưu rule version mới; chạy lại toàn bộ 100 dòng và bổ sung dữ liệu đại diện khác. Nếu false negative ở nhóm trọng yếu vẫn còn hoặc không thể giải thích, dừng mở rộng automation và giữ quy trình thủ công.

Báo cáo pilot nên lưu snapshot ID, rule version, số dòng, confusion/error breakdown, thời gian máy, review, rework, ngoại lệ, log, owner, quyết định và điều kiện chạy lại.

## 19. Checklist trước khi đưa automation vào vận hành

1. **Bước được chọn:** công việc lặp có phạm vi và đầu ra rõ chưa?
2. **Quy trình thủ công:** đã ghi các bước, người thực hiện, nguồn dữ liệu và thời gian baseline chưa?
3. **Quy tắc:** điều kiện, thứ tự ưu tiên, ngày làm việc, ngưỡng và ngoại lệ có được chủ nghiệp vụ duyệt chưa?
4. **Dữ liệu:** nguồn sự thật, snapshot, schema, UOM, timezone và completeness đã xác định chưa?
5. **Phạm vi hành động:** automation chỉ đọc/phân loại hay có ghi dữ liệu/gửi thông báo? Quyền tương ứng đã được duyệt chưa?
6. **Bộ dữ liệu thử:** có đường đi thuận lợi, dữ liệu thiếu/sai, trạng thái hủy/chặn và tình huống biên chưa?
7. **So sánh:** thủ công và tự động dùng cùng snapshot, cùng rule và cùng tiêu chí chưa?
8. **Độ chính xác:** có đo exact match, false positive, false negative và exception capture không?
9. **Thời gian:** có tính cả rà soát, sửa lỗi, hỗ trợ và vận hành không?
10. **Idempotency:** chạy lại có tạo worklist/tác vụ trùng không?
11. **Bảo mật:** service account có quyền tối thiểu; secret và log được bảo vệ không?
12. **Audit:** có run ID, snapshot, rule version, người chạy, số dòng và kết quả không?
13. **Ngoại lệ:** mỗi loại lỗi có owner, deadline, trạng thái và cách đóng không?
14. **Giám sát:** có cảnh báo job lỗi, output thiếu, backlog và sai khác bất thường không?
15. **Dừng/khôi phục:** có stop switch và quy trình thủ công thay thế không?
16. **Quyết định mở rộng:** chủ quy trình đã xem kết quả và chấp nhận rủi ro còn lại chưa?

## Ghi nhớ

Một thử nghiệm workflow automation có chất lượng bắt đầu từ **một bước lặp với quy tắc rõ**, không bắt đầu từ việc chọn công cụ. Hãy ghi quy trình thủ công, xác định nguồn dữ liệu và rule có thứ tự, chạy automation trên cùng snapshot ở chế độ an toàn, rồi so sánh từng dòng về **độ chính xác, ngoại lệ, thời gian và công sức rà soát**. Giữ con người ở bước quyết định có rủi ro, cấp quyền tối thiểu, lưu run ID/rule version và chuẩn bị đường quay lại thủ công. Chỉ mở rộng khi bằng chứng cho thấy kết quả đúng, có thể giải thích, vận hành được và phù hợp với kiểm soát của quy trình ERP.
