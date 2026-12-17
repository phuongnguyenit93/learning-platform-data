# Đối chiếu chỉ tiêu khi báo cáo cũ dùng ngày hóa đơn còn ERP dùng ngày ghi sổ

## 1. Mục tiêu và nguyên nhân chênh lệch

Trong dự án **ERP_IMPLEMENTATION**, một báo cáo cũ có thể phân nhóm doanh thu, mua hàng hoặc công nợ theo ngày hóa đơn. ERP mới lại cung cấp báo cáo mặc định lọc theo ngày ghi sổ. Hai ngày này phục vụ hai mục đích khác nhau. Khi hóa đơn được lập vào cuối kỳ nhưng chỉ được ghi sổ ở kỳ sau, báo cáo theo ngày hóa đơn và báo cáo theo ngày ghi sổ sẽ phân bổ giá trị vào hai kỳ khác nhau.

Ví dụ, hóa đơn có ngày hóa đơn 31/12 nhưng được ghi sổ ngày 02/01. Báo cáo theo ngày hóa đơn đưa hóa đơn vào tháng 12; báo cáo theo ngày ghi sổ đưa bút toán vào tháng 1. Nếu nhóm triển khai chỉ đổi bộ lọc từ ngày hóa đơn sang ngày ghi sổ mà không xác nhận mục đích báo cáo, người dùng có thể cho rằng doanh thu hoặc công nợ đã biến mất khỏi tháng 12.

**Đối chiếu chỉ tiêu theo hai loại ngày** là quá trình xác định ý nghĩa của từng chỉ tiêu, chọn đúng trường ngày làm tiêu chí phân kỳ, giải thích các giao dịch nằm khác kỳ và chứng minh tổng dữ liệu giữa báo cáo cũ và ERP có thể đối chiếu được. Việc đối chiếu phải giữ nguyên cả ngày hóa đơn và ngày ghi sổ để truy vết.

Sau bài học, người học có thể:

1. Phân biệt ngày hóa đơn, ngày chứng từ, ngày ghi sổ và các mốc thời gian liên quan.
2. Xác định báo cáo đang trả lời câu hỏi về phát hành hóa đơn hay ghi nhận kế toán.
3. Mapping bộ lọc ngày của báo cáo cũ sang trường ngày phù hợp trên ERP.
4. Phân tích giao dịch có ngày hóa đơn và ngày ghi sổ thuộc hai kỳ khác nhau.
5. Xây dựng cầu nối đối soát giữa báo cáo theo ngày hóa đơn và báo cáo theo ngày ghi sổ.
6. Xử lý hóa đơn chưa ghi sổ, hóa đơn ghi sổ muộn, credit note, đảo bút toán và điều chỉnh.
7. Thiết kế kiểm thử, phê duyệt định nghĩa và quản lý thay đổi báo cáo.

## 2. Phân biệt các loại ngày trong quy trình ERP

### 2.1. Ngày hóa đơn (Invoice Date)

Ngày hóa đơn là ngày được ghi trên hóa đơn do người bán hoặc nhà cung cấp phát hành. Ngày này thường phục vụ theo dõi thời điểm hóa đơn được phát hành, phân tích khối lượng hóa đơn theo ngày/tháng, tra cứu chứng từ theo thông tin trên hóa đơn, xác định một số điều kiện thương mại hoặc thuế theo quy định áp dụng và đối chiếu hóa đơn giữa bên mua và bên bán.

Ngày hóa đơn không tự động quyết định kỳ ghi nhận kế toán. Việc ghi nhận phụ thuộc quy tắc kế toán, thời điểm phát sinh nghĩa vụ, kiểm soát kỳ và chính sách doanh nghiệp.

### 2.2. Ngày chứng từ (Document Date)

Ngày chứng từ là trường ngày gắn với chứng từ trong ERP. Ở nhiều hệ thống, trường này lưu ngày trên chứng từ nguồn, thường tương ứng với ngày hóa đơn đối với hóa đơn mua/bán. Tuy nhiên, ý nghĩa chính xác phụ thuộc loại chứng từ và cấu hình.

Không mặc định ngày chứng từ luôn bằng ngày hóa đơn. Với chứng từ điều chỉnh, chứng từ nội bộ, phiếu nhập hoặc journal, ngày chứng từ có thể mang ý nghĩa khác. Cần xác nhận định nghĩa trường trong hệ thống và loại đối tượng.

### 2.3. Ngày ghi sổ (Posting Date)

Ngày ghi sổ là ngày ERP sử dụng để ghi nhận bút toán vào sổ cái và xác định kỳ kế toán. Trường này thường ảnh hưởng kỳ kế toán nhận bút toán, Trial Balance và báo cáo tài chính theo kỳ, số dư tài khoản tại ngày chốt, kiểm soát kỳ mở/đóng và quy trình khóa sổ.

Ngày ghi sổ có thể khác ngày hóa đơn do hóa đơn được nhận muộn, chờ kiểm tra, chờ phê duyệt, kỳ cũ đã đóng hoặc cần ghi nhận ở kỳ hiện tại theo chính sách.

### 2.4. Các mốc ngày khác

| Trường ngày | Ý nghĩa thường gặp | Báo cáo có thể sử dụng |
|---|---|---|
| Invoice date | Ngày ghi trên hóa đơn. | Số lượng/giá trị hóa đơn phát hành theo ngày hóa đơn. |
| Document date | Ngày chứng từ được ghi nhận trên ERP. | Tra cứu và phân tích theo ngày chứng từ nếu định nghĩa phù hợp. |
| Posting date | Ngày hạch toán vào sổ. | Sổ cái, trial balance, doanh thu/chi phí theo kỳ ghi nhận. |
| Tax date / tax point date | Ngày xác định nghĩa vụ thuế theo quy định và cấu hình. | Báo cáo thuế theo mốc áp dụng. |
| Delivery/service date | Ngày giao hàng hoặc cung cấp dịch vụ. | Phân tích giao hàng, thực hiện hợp đồng hoặc ghi nhận theo chính sách. |
| Due date | Ngày đến hạn thanh toán. | Tuổi nợ, lịch thu/chi và dự báo dòng tiền. |
| Entry/creation timestamp | Thời điểm người dùng/hệ thống tạo bản ghi. | Theo dõi xử lý, kiểm soát độ trễ và audit. |
| Clearing date | Ngày khoản phải thu/phải trả được đối trừ hoặc thanh toán. | Phân tích thu hồi và thanh toán. |

Các trường có thể trùng giá trị trong giao dịch thông thường, nhưng không vì vậy mà có thể thay thế cho nhau. Khi mapping báo cáo, phải ghi rõ trường ngày nào đang được dùng và vì sao.

## 3. Xác định câu hỏi nghiệp vụ của báo cáo

### 3.1. Báo cáo theo ngày hóa đơn

Ví dụ câu hỏi: trong tháng này đã phát hành bao nhiêu hóa đơn; giá trị hóa đơn phát hành theo khách hàng là bao nhiêu; hóa đơn của nhà cung cấp nào được lập trong kỳ; số lượng chứng từ theo ngày hóa đơn có tăng đột biến không; danh sách hóa đơn nhận được có khớp danh sách do đối tác phát hành không.

Đây là góc nhìn theo thời điểm chứng từ được phát hành hoặc mang ngày trên hóa đơn. Nó không nhất thiết phản ánh số bút toán đã ghi vào sổ trong cùng kỳ.

### 3.2. Báo cáo theo ngày ghi sổ

Ví dụ câu hỏi: kỳ này đã ghi nhận bao nhiêu doanh thu/chi phí; giá trị nào đã vào sổ cái trước khi khóa kỳ; Trial Balance tại ngày chốt là bao nhiêu; bút toán nào được ghi nhận trong kỳ hiện tại; có giao dịch nào ghi sổ muộn so với ngày hóa đơn không.

Đây là góc nhìn theo thời điểm kế toán ghi nhận. Với báo cáo tài chính và đối chiếu sổ cái, ngày ghi sổ thường là trường quyết định kỳ kế toán, theo chính sách và chuẩn mực áp dụng.

### 3.3. Một báo cáo có thể cần cả hai góc nhìn

Nếu người dùng cần vừa theo dõi hóa đơn phát hành vừa kiểm soát ghi nhận kế toán, không nên ép một trường ngày phục vụ cả hai câu hỏi. Có thể giữ báo cáo hóa đơn theo Invoice/Document Date, cung cấp báo cáo kế toán theo Posting Date, thêm cột chênh lệch số ngày giữa hai mốc, cung cấp bộ lọc ngày độc lập hoặc xây báo cáo đối chiếu giao dịch có ngày hóa đơn khác kỳ ghi sổ.

Tên báo cáo và nhãn bộ lọc phải thể hiện rõ góc nhìn. Tránh đặt tên chung như “Doanh thu tháng” khi chưa nói tháng theo ngày hóa đơn, ngày giao hàng hay ngày ghi sổ.

## 4. Quy tắc chọn trường ngày khi mapping

### 4.1. Mapping theo mục đích, không theo tên cột

| Mục đích báo cáo | Trường ngày ưu tiên xem xét | Điều cần xác nhận |
|---|---|---|
| Danh sách hóa đơn phát hành trong kỳ | Invoice Date hoặc Document Date đã xác nhận tương đương | Có bao gồm hóa đơn chưa ghi sổ không? |
| Doanh thu đã ghi nhận trong kỳ | Posting Date của bút toán doanh thu | Chính sách ghi nhận doanh thu và trạng thái chứng từ. |
| Chi phí đã ghi nhận trong kỳ | Posting Date của bút toán chi phí | Accrual, hóa đơn đến muộn và phân bổ kỳ. |
| Trial Balance | Posting Date/kỳ kế toán | Số dư đầu kỳ, phát sinh và bút toán điều chỉnh. |
| Tuổi nợ | Due Date so với Report Date | Quy tắc ngày đến hạn, thanh toán và credit allocation. |
| Đối chiếu hóa đơn đối tác | Invoice Date và invoice reference | Định danh hóa đơn và mốc ngày nguồn. |
| Thuế | Tax Date hoặc trường được quy định | Yêu cầu pháp lý, cấu hình thuế và kỳ kê khai. |
| Độ trễ xử lý hóa đơn | Received/Created Timestamp và Posting Date | Múi giờ, ngày nghỉ và trạng thái chờ. |

### 4.2. Không thay Posting Date bằng Invoice Date để ép khớp

Nếu ERP ghi sổ ngày 02/01 cho hóa đơn ngày 31/12, không tự sửa Posting Date về 31/12 chỉ để báo cáo tháng 12 giống hệ thống cũ. Việc đổi ngày ghi sổ có thể ghi bút toán vào kỳ đã đóng, làm sai Trial Balance hoặc báo cáo tài chính đã chốt, vi phạm quy trình phê duyệt và audit trail hoặc tạo khác biệt với thời điểm ghi nhận được kế toán phê duyệt.

Nếu báo cáo cần theo ngày hóa đơn, hãy dùng trường Invoice/Document Date đã được xác nhận hoặc xây một góc nhìn riêng. Nếu cần báo cáo theo ngày ghi sổ, giữ Posting Date và giải thích giao dịch khác kỳ.

### 4.3. Không suy ra ngày hóa đơn từ ngày ghi sổ

Nếu dữ liệu lịch sử không còn Invoice Date, không tự điền bằng Posting Date mà không đánh dấu. Cần tìm nguồn chứng từ hoặc kho lưu trữ có thể xác minh; nếu không khôi phục được, để null/unknown theo quy tắc và ghi rõ giới hạn. Nếu cần một ngày thay thế cho báo cáo kỹ thuật, đặt tên là ngày ước lượng/derived date, không gọi là Invoice Date. Ghi nguồn, phương pháp suy ra, owner phê duyệt và mức tin cậy.

## 5. Tác động tới kỳ báo cáo và tổng chỉ tiêu

### 5.1. Ví dụ hóa đơn qua ranh giới tháng

Giả sử doanh nghiệp có hai hóa đơn:

| Hóa đơn | Ngày hóa đơn | Ngày ghi sổ | Giá trị |
|---|---|---|---:|
| INV-100 | 31/12/2025 | 02/01/2026 | 120.000.000 |
| INV-101 | 03/01/2026 | 03/01/2026 | 80.000.000 |

Không có credit note, thuế hoặc điều chỉnh trong ví dụ.

**Báo cáo theo ngày hóa đơn:**

- Tháng 12/2025: 120.000.000 đồng.
- Tháng 01/2026: 80.000.000 đồng.

**Báo cáo theo ngày ghi sổ:**

- Tháng 12/2025: 0 đồng.
- Tháng 01/2026: 200.000.000 đồng.

Tổng hai tháng đều là 200.000.000 đồng, nhưng phân bổ theo tháng khác nhau. Đây là chênh lệch thời điểm, không nhất thiết là thiếu hoặc thừa dữ liệu.

### 5.2. Bảng cầu nối theo kỳ

| Kỳ | Theo ngày hóa đơn | Theo ngày ghi sổ | Chênh lệch posting-date view trừ invoice-date view |
|---|---:|---:|---:|
| 12/2025 | 120.000.000 | 0 | -120.000.000 |
| 01/2026 | 80.000.000 | 200.000.000 | +120.000.000 |
| **Tổng** | **200.000.000** | **200.000.000** | **0** |

Phải có bảng giao dịch chi tiết giải thích 120 triệu được chuyển từ kỳ hóa đơn tháng 12 sang kỳ ghi sổ tháng 1. Không nên chỉ ghi một dòng “khác ngày” mà không chỉ ra chứng từ cụ thể.

### 5.3. Phân biệt chênh lệch thời điểm và chênh lệch dữ liệu

| Loại chênh lệch | Dấu hiệu | Cách xử lý |
|---|---|---|
| Timing difference | Cùng chứng từ, cùng giá trị, khác kỳ do hai loại ngày. | Lập date bridge theo invoice và posting date. |
| Missing record | Có hóa đơn nguồn nhưng không có bản ghi đích. | Kiểm tra extract, mapping, trạng thái và lỗi nạp. |
| Duplicate | Một hóa đơn bị đếm nhiều lần do join hoặc import. | Kiểm tra grain, key và quan hệ. |
| Amount variance | Cùng hóa đơn nhưng giá trị khác. | Kiểm tra thuế, currency, rounding, credit và adjustment. |
| Status difference | Hóa đơn draft/parked ở một phía nhưng posted ở phía kia. | Chuẩn hóa phạm vi trạng thái trước khi so sánh. |
| Mapping difference | Mã công ty, tài khoản hoặc loại chứng từ khác. | Kiểm tra bảng mapping và phạm vi pháp nhân. |

Không gộp tất cả chênh lệch vào nhóm timing. Timing chỉ được xác nhận khi tìm thấy cùng chứng từ và chứng minh được hai ngày khác nhau là nguyên nhân.

## 6. Mapping báo cáo cũ sang ERP

### 6.1. Lập Report Mapping Specification

Với mỗi báo cáo, ghi:

- Report ID, tên báo cáo, business owner và user group.
- Câu hỏi nghiệp vụ và chỉ tiêu cần giữ.
- Grain: một dòng theo hóa đơn, dòng hóa đơn, bút toán hay khách hàng/tháng.
- Trường ngày hiện dùng trong báo cáo cũ.
- Trường ngày đích trên ERP và ý nghĩa thực tế.
- Bộ lọc ngày, kỳ, trạng thái và pháp nhân.
- Measure, công thức, currency và cách làm tròn.
- Quy tắc xử lý hóa đơn khác kỳ.
- Nguồn chuẩn, mapping và lineage.
- Báo cáo đối chiếu, ngưỡng và người phê duyệt.

### 6.2. Bảng mapping ngày

| Thành phần cũ | Logic cũ | Trường đích ERP | Quy tắc mapping |
|---|---|---|---|
| Invoice period | Tháng của invoice date | Invoice Date/Document Date đã xác nhận | Giữ ngày trên hóa đơn; không thay bằng posting date. |
| Accounting period | Có thể đang dùng invoice date nhưng được hiểu là kỳ kế toán | Posting Date/Fiscal Period | Phải xác nhận lại với Finance; không kế thừa tên cũ một cách máy móc. |
| Report run date | Ngày người dùng chạy báo cáo | Report Date parameter | Không dùng làm ngày giao dịch. |
| Due aging | Report date so với due date | Due Date + Report Date | Giữ riêng hai trường và quy tắc bucket. |
| Processing delay | Thời điểm nhận hóa đơn đến lúc ghi sổ | Received/Created Timestamp và Posting Date | Tính độ trễ, không thay thế ngày hóa đơn. |

### 6.3. Mapping measure phải gắn với date role

Một measure có thể được phân tích theo nhiều vai trò ngày:

- Invoice amount by invoice date.
- Posted amount by posting date.
- Tax amount by tax date.
- Outstanding amount at report date.
- Payment amount by clearing date.

Không dùng cùng một measure nhưng đổi date filter mà không đổi tên hoặc mô tả. Nếu cung cấp nhiều date role, cần nêu rõ cùng một hóa đơn có thể xuất hiện ở các kỳ khác nhau tùy góc nhìn.

## 7. Thiết kế mô hình dữ liệu có nhiều vai trò ngày

### 7.1. Lưu riêng các trường ngày

Mô hình dữ liệu nên giữ riêng:

- Invoice/document date.
- Posting date và fiscal period.
- Tax date nếu có.
- Delivery/service date nếu có.
- Due date.
- Created/received timestamp.
- Clearing date.

Không ghi đè một trường bằng trường khác khi đồng bộ hoặc xây data mart. Cần giữ source field, target field, timezone và nguồn xác định ngày.

### 7.2. Role-playing date dimension

Trong mô hình phân tích, có thể dùng một Date Dimension được liên kết theo nhiều vai trò:

~~~text
                 Date Dimension
                  /    |     \
                 /     |      \
       Invoice Date  Posting Date  Due Date
                \       |       /
                  Invoice Fact
~~~

Khi người dùng chọn tháng hóa đơn, measure được lọc qua Invoice Date. Khi chọn kỳ ghi sổ, measure được lọc qua Posting Date. Với due aging, phép tính sử dụng Due Date và Report Date. Các quan hệ ngày cần được đặt tên rõ trong semantic model để tránh bộ lọc tác động nhầm.

### 7.3. Fact grain và join

Nếu fact ở grain invoice line nhưng join với bảng payment allocation có nhiều dòng cho một invoice, tổng invoice amount có thể bị nhân lên. Cần:

- Xác định grain của invoice fact và payment fact riêng.
- Aggregate payment allocation về đúng cấp trước khi join nếu measure yêu cầu.
- Dùng invoice key ổn định theo pháp nhân và hệ thống.
- Phân biệt ngày của invoice header và ngày của journal line.
- Tránh đếm số hóa đơn bằng số dòng join; dùng distinct business key theo phạm vi.

## 8. Xử lý hóa đơn chưa ghi sổ, ghi sổ muộn và khác kỳ

### 8.1. Hóa đơn đã nhận nhưng chưa ghi sổ

Một hóa đơn có thể có Invoice Date nhưng chưa có Posting Date vì đang chờ kiểm tra, phê duyệt hoặc điều kiện nghiệp vụ. Trong báo cáo theo ngày hóa đơn, nó có thể xuất hiện nếu phạm vi báo cáo bao gồm hóa đơn đã nhận. Trong báo cáo kế toán theo Posting Date, nó chưa thuộc kỳ ghi sổ.

Phải phân biệt trạng thái Received/parked/draft, Validated/approved, Posted và Rejected/cancelled. Không cộng hóa đơn chưa ghi sổ vào doanh thu hoặc chi phí đã ghi nhận nếu báo cáo đo số liệu kế toán. Có thể cung cấp một chỉ tiêu riêng “hóa đơn chờ ghi sổ” để quản lý backlog.

### 8.2. Hóa đơn ghi sổ muộn

Nếu hóa đơn có ngày 31/12 nhưng được ghi sổ ngày 02/01:

- Báo cáo hóa đơn phát hành theo Invoice Date ghi nhận ở tháng 12.
- Báo cáo kế toán theo Posting Date ghi nhận ở tháng 1.
- Báo cáo độ trễ ghi sổ có thể ghi nhận hai ngày và tính thời gian chờ.
- Báo cáo cutoff phải thể hiện hóa đơn chưa được ghi sổ tại thời điểm chốt tháng 12.

Việc ghi nhận ở kỳ nào phải theo chính sách kế toán và phê duyệt của Finance. Mapping báo cáo không được tự thay đổi kỳ ghi sổ.

### 8.3. Bút toán điều chỉnh và đảo

Một hóa đơn có thể được ghi sổ, sau đó đảo hoặc điều chỉnh. Báo cáo theo ngày hóa đơn có thể vẫn cần hiển thị hóa đơn gốc và trạng thái hiện tại; báo cáo theo ngày ghi sổ cần phản ánh cả bút toán gốc và bút toán đảo theo kỳ thực tế.

Phải xác định measure là giá trị hóa đơn phát hành gộp, giá trị hóa đơn còn hiệu lực tại ngày báo cáo, giá trị đã ghi sổ trong kỳ hay giá trị bút toán ròng sau đảo/điều chỉnh.

Không xóa hóa đơn gốc khỏi lịch sử khi có reversal. Giữ liên kết chứng từ gốc và chứng từ đảo.

## 9. Các trường hợp đặc biệt cần kiểm soát

### 9.1. Hóa đơn và credit note khác kỳ

Credit note có ngày phát hành và ngày ghi sổ riêng. Nếu credit note tháng 1 điều chỉnh hóa đơn tháng 12:

- Báo cáo phát hành hóa đơn có thể hiển thị credit note trong tháng 1.
- Báo cáo số dư công nợ tại ngày báo cáo phải phản ánh khoản điều chỉnh khi được áp dụng.
- Báo cáo kế toán theo Posting Date đưa bút toán vào kỳ ghi sổ đã được phê duyệt.

Không tự chuyển credit note về kỳ của hóa đơn gốc nếu chứng từ được ghi sổ ở kỳ khác và không có phê duyệt phù hợp.

### 9.2. Hóa đơn nhiều dòng và nhiều bút toán

Một invoice header có nhiều invoice line; một invoice có thể tạo nhiều journal line do tài khoản, thuế hoặc dimension khác nhau. Khi báo cáo ở grain hóa đơn:

- Tổng hợp journal/line về invoice key trước khi đếm hóa đơn.
- Không đếm một invoice nhiều lần do có nhiều tài khoản.
- Giữ liên kết header-line-journal để drill-through.
- Kiểm tra tổng line amount và journal amount theo quy tắc.

### 9.3. Hóa đơn ngoại tệ

Ngày hóa đơn, ngày ghi sổ và ngày tỷ giá có thể khác nhau. Cần giữ transaction currency và transaction amount, local/company currency amount, exchange rate type, rate date và rate value, cùng quy tắc quy đổi/đánh giá lại theo chính sách.

Không so trực tiếp tổng tiền khác currency. Khi đối chiếu báo cáo, phải thống nhất loại tiền và nguồn tỷ giá; sai lệch do tỷ giá cần tách khỏi sai lệch do ngày.

### 9.4. Múi giờ và ranh giới ngày

Trường timestamp có thể được lưu theo UTC nhưng hiển thị theo múi giờ pháp nhân. Trường date-only có thể không mang giờ. Cần xác định timezone lưu trữ và timezone báo cáo, ngày nghiệp vụ của pháp nhân, quy tắc chuyển timestamp thành date và khoảng lọc ngày bắt đầu/kết thúc có bao gồm thời điểm cuối ngày không.

Không cộng hoặc trừ ngày tùy tiện khi chuyển timezone. Một timestamp gần nửa đêm UTC có thể thuộc ngày khác ở Việt Nam; phải dùng timezone đã được thống nhất.

## 10. Thiết kế báo cáo đối chiếu hai góc nhìn

### 10.1. Các cột nên có

| Cột | Mục đích |
|---|---|
| Company/legal entity | Phạm vi pháp nhân. |
| Invoice ID | Khóa chứng từ. |
| Supplier/customer | Đối tượng nghiệp vụ. |
| Invoice Date | Ngày trên hóa đơn. |
| Posting Date | Ngày ghi sổ. |
| Fiscal Period | Kỳ kế toán. |
| Document status | Draft, parked, posted, reversed hoặc cancelled. |
| Invoice amount | Giá trị hóa đơn theo định nghĩa. |
| Posted amount | Giá trị đã ghi sổ theo định nghĩa. |
| Currency | Đồng tiền giao dịch và đồng tiền báo cáo. |
| Date difference | Số ngày giữa ngày ghi sổ và ngày hóa đơn nếu có ý nghĩa. |
| Timing category | Cùng kỳ, ghi sổ muộn, chưa ghi sổ hoặc điều chỉnh. |
| Source/reference | Hệ thống nguồn và chứng từ liên quan. |

### 10.2. Phân loại timing

| Phân loại | Điều kiện ví dụ | Cách trình bày |
|---|---|---|
| Same-period | Invoice Date và Posting Date cùng kỳ. | Không có chênh lệch phân kỳ. |
| Posted later | Invoice Date ở kỳ trước, Posting Date ở kỳ sau. | Đưa vào cầu nối kỳ và báo cáo độ trễ. |
| Not posted | Có Invoice Date nhưng chưa có Posting Date. | Theo dõi backlog; loại khỏi posted measure. |
| Posted earlier/exception | Posting Date trước Invoice Date do điều chỉnh hoặc dữ liệu đặc thù. | Review theo chính sách; không tự coi là hợp lệ. |
| Reversed/adjusted | Có bút toán đảo hoặc điều chỉnh. | Hiển thị liên kết và kỳ của từng bút toán. |

### 10.3. Cầu nối theo kỳ

~~~text
Invoice-date amount for period
+/- Timing differences from posting-date allocation
+/- Status, reversal and adjustment differences
+/- Currency and rounding differences
= Posted amount for the comparable scope
~~~

Đây là khung phân tích, không phải công thức bút toán. Mỗi khoản chênh lệch phải có danh sách chứng từ cụ thể và nguyên nhân. Không dùng một khoản “other difference” không giải thích để ép hai tổng bằng nhau.

## 11. Quy trình mapping và đối soát

### Bước 1 – Thu thập định nghĩa báo cáo cũ

Ghi bộ lọc ngày đang dùng, loại chứng từ, trạng thái, grain, measure, nguồn dữ liệu và ví dụ đầu ra đã được business owner xác nhận.

### Bước 2 – Xác nhận mục đích

Hỏi báo cáo dùng để đo hóa đơn phát hành, giao dịch đã ghi nhận kế toán, công nợ tại ngày chốt, thuế hay độ trễ xử lý. Nếu có nhiều mục đích, tách các góc nhìn.

### Bước 3 – Xác định trường ngày ERP

Kiểm tra ý nghĩa Invoice/Document Date, Posting Date, Tax Date, Due Date và các timestamp. Xác nhận trường với process/data owner và tài liệu cấu hình được phê duyệt.

### Bước 4 – Mapping measure và filter

Ghi measure, grain, trạng thái được tính, ngày lọc, kỳ, timezone, currency và quy tắc reversal/credit.

### Bước 5 – Tạo tập giao dịch đối chiếu

Dùng invoice key và posting document reference để ghép từng chứng từ. Tách same-period, cross-period, not-posted, reversed và amount variance.

### Bước 6 – Phân tích chênh lệch

Lập bridge theo kỳ, theo pháp nhân và theo loại chênh lệch. Không chỉ so tổng tháng.

### Bước 7 – Review và ký

Finance xác nhận Posting Date/kỳ kế toán; process owner xác nhận Invoice Date và nhu cầu nghiệp vụ; data owner xác nhận mapping; technical owner xác nhận pipeline và lineage.

### Bước 8 – Phát hành và quản lý thay đổi

Đặt tên báo cáo/bộ lọc rõ ràng, thông báo người dùng, lưu mapping version và có quy trình thay đổi định nghĩa.

## 12. Kiểm thử báo cáo

### 12.1. Các tình huống tối thiểu

| Test | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Same period | Invoice Date và Posting Date cùng tháng. | Hai góc nhìn đưa chứng từ vào cùng kỳ. |
| Cross-period | Invoice 31/12, posting 02/01. | Invoice view tháng 12; posting view tháng 1. |
| Not posted | Có ngày hóa đơn, chưa có ngày ghi sổ. | Có trong báo cáo hóa đơn nếu phạm vi cho phép; không có trong posted amount. |
| Late posting | Hóa đơn nhận cuối kỳ, phê duyệt và ghi sổ kỳ sau. | Có timing difference được giải thích. |
| Credit note | Credit note khác kỳ với invoice gốc. | Hiển thị đúng ngày phát hành và kỳ ghi sổ. |
| Reversal | Bút toán gốc và bút toán đảo khác kỳ. | Không xóa lịch sử; net posting phản ánh đúng kỳ. |
| Foreign currency | Invoice và posting dùng tỷ giá khác ngày. | So sánh cùng currency và tách FX variance. |
| Multiple lines | Một invoice có nhiều line/journal line. | Không đếm hoặc cộng trùng ở grain invoice. |
| Timezone boundary | Timestamp gần nửa đêm UTC. | Ngày báo cáo theo timezone pháp nhân đã định nghĩa. |
| Closed period | Posting Date đề xuất vào kỳ đã khóa. | Bị kiểm soát theo quy trình, không tự sửa ngày. |

### 12.2. Đối soát mẫu

Với ví dụ INV-100 và INV-101:

- Kiểm tra Invoice Date và Posting Date ở từng chứng từ.
- Chạy báo cáo tháng 12 theo Invoice Date: 120.000.000 đồng.
- Chạy báo cáo tháng 12 theo Posting Date: 0 đồng.
- Chạy báo cáo tháng 1 theo Invoice Date: 80.000.000 đồng.
- Chạy báo cáo tháng 1 theo Posting Date: 200.000.000 đồng.
- Xác nhận tổng hai kỳ đều 200.000.000 đồng.
- Lưu chứng từ INV-100 làm bằng chứng timing difference.

Nếu tổng hai kỳ không khớp, mở rộng điều tra sang missing/duplicate, trạng thái, credit/reversal, currency, mapping pháp nhân và cutoff. Không kết luận mọi chênh lệch đều do khác ngày.

## 13. Phân quyền và trách nhiệm phê duyệt

| Vai trò | Trách nhiệm |
|---|---|
| Business/report owner | Xác nhận câu hỏi nghiệp vụ, measure, bộ lọc và tên báo cáo. |
| Finance/controller | Xác nhận Posting Date, kỳ kế toán, trạng thái ghi nhận và đối chiếu GL. |
| AP/AR process owner | Xác nhận Invoice Date, due date, trạng thái hóa đơn và khoản mở. |
| Data owner | Xác nhận source field, mapping, lineage và chất lượng dữ liệu. |
| ERP/report technical owner | Triển khai query, date role, filter và hiệu năng. |
| Analytics/data platform owner | Quản lý date dimension, semantic model và refresh. |
| Security owner | Kiểm tra quyền xem, export và phạm vi pháp nhân. |

Không để nhóm kỹ thuật tự quyết định ngày nào là định nghĩa nghiệp vụ. Finance và process owner phải phê duyệt riêng các góc nhìn có ý nghĩa khác nhau.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi Invoice Date bằng Posting Date | Phân bổ sai kỳ và giải thích sai chênh lệch. | Lưu riêng và định nghĩa rõ từng trường. |
| Dùng Posting Date cho mọi báo cáo | Mất góc nhìn hóa đơn phát hành và đối chiếu đối tác. | Chọn date role theo mục đích. |
| Dùng Invoice Date cho báo cáo tài chính | Có thể đưa chứng từ chưa ghi sổ vào sai kỳ. | Dùng Posting Date cho góc nhìn kế toán theo chính sách. |
| Sửa Posting Date để khớp báo cáo cũ | Vi phạm kiểm soát kỳ và audit trail. | Sửa mapping/báo cáo, không ép ngày hạch toán. |
| Điền Invoice Date bằng Posting Date khi thiếu dữ liệu | Tạo ngày giả và che mất giới hạn lịch sử. | Để unknown hoặc gắn nhãn derived date có nguồn. |
| Chỉ so tổng tháng | Không xác định được chứng từ gây chênh lệch. | Lập date bridge theo invoice key. |
| Bỏ qua hóa đơn chưa ghi sổ | Không thấy backlog cuối kỳ. | Báo cáo riêng hóa đơn pending/unposted. |
| Đếm invoice theo số journal line | Đếm trùng chứng từ nhiều dòng. | Chọn đúng grain và distinct invoice key. |
| Bỏ qua timezone | Giao dịch sát ranh giới ngày rơi vào kỳ sai. | Chuẩn hóa timezone và date boundary. |
| Gộp timing với amount variance | Không phân biệt sai kỳ và sai giá trị. | Phân loại variance riêng. |

## 15. Bài tập thực hành

Doanh nghiệp đang dùng báo cáo hóa đơn cũ lọc theo ngày hóa đơn. Sau triển khai ERP, báo cáo mặc định lọc theo ngày ghi sổ. Finance yêu cầu báo cáo kế toán theo kỳ ghi sổ; bộ phận kinh doanh vẫn cần báo cáo số lượng/giá trị hóa đơn phát hành theo ngày hóa đơn.

Hai hóa đơn minh họa:

| Hóa đơn | Ngày hóa đơn | Ngày ghi sổ | Giá trị |
|---|---|---|---:|
| INV-100 | 31/12/2025 | 02/01/2026 | 120.000.000 |
| INV-101 | 03/01/2026 | 03/01/2026 | 80.000.000 |

Không có credit note, thuế hoặc điều chỉnh trong dữ kiện này.

**Yêu cầu:**

1. Xác định trường ngày phù hợp cho báo cáo hóa đơn phát hành và báo cáo kế toán.
2. Tính tổng tháng 12/2025 và tháng 01/2026 theo từng góc nhìn.
3. Giải thích chênh lệch 120.000.000 đồng giữa hai kỳ.
4. Đề xuất các cột trong báo cáo đối chiếu.
5. Nêu cách xử lý hóa đơn có ngày hóa đơn nhưng chưa ghi sổ.
6. Nêu các kiểm thử cần có trước khi thay báo cáo cũ.

### 15.1. Hướng tự đối chiếu

| Kỳ | Theo ngày hóa đơn | Theo ngày ghi sổ |
|---|---:|---:|
| 12/2025 | 120.000.000 | 0 |
| 01/2026 | 80.000.000 | 200.000.000 |
| **Tổng** | **200.000.000** | **200.000.000** |

INV-100 là timing difference: ngày hóa đơn thuộc tháng 12 nhưng ngày ghi sổ thuộc tháng 1. Báo cáo phát hành hóa đơn dùng Invoice Date; báo cáo kế toán dùng Posting Date. Không sửa Posting Date để đưa INV-100 về tháng 12. Hóa đơn chưa ghi sổ có thể xuất hiện trong báo cáo hóa đơn nếu phạm vi cho phép, nhưng không được tính vào posted amount.

## 16. Checklist mapping và đối chiếu hai loại ngày

### Định nghĩa

- [ ] Đã xác định báo cáo đo hóa đơn phát hành, ghi nhận kế toán, thuế, công nợ hay độ trễ xử lý.
- [ ] Invoice Date, Document Date và Posting Date được định nghĩa riêng.
- [ ] Due Date, Tax Date, Delivery/Service Date và timestamp không bị dùng thay nhau.
- [ ] Grain, measure, trạng thái và bộ lọc được business owner xác nhận.

### Mapping và dữ liệu

- [ ] Trường ngày cũ được map sang trường đích đúng ý nghĩa.
- [ ] Giữ riêng Invoice Date và Posting Date trong dữ liệu.
- [ ] Có invoice key và posting document reference để đối chiếu.
- [ ] Có timezone, fiscal period và date boundary rõ.
- [ ] Hóa đơn unposted, late posting, credit note và reversal được phân loại.
- [ ] Không tự điền ngày thay thế mà không gắn nhãn và nguồn.

### Đối soát và nghiệm thu

- [ ] Có báo cáo theo Invoice Date và theo Posting Date khi cả hai nhu cầu tồn tại.
- [ ] Có date bridge cho giao dịch khác kỳ.
- [ ] Timing difference được tách khỏi missing, duplicate và amount variance.
- [ ] Đối chiếu ở cấp chứng từ, không chỉ tổng tháng.
- [ ] Test cross-period, unposted, reversal, currency và timezone đã đạt.
- [ ] Finance, process owner, data owner và technical owner ký đúng phạm vi.
- [ ] Tên báo cáo/bộ lọc thể hiện rõ loại ngày đang sử dụng.

**Đầu ra cần đạt:** bảng định nghĩa date role, mapping báo cáo cũ sang Invoice Date/Document Date/Posting Date phù hợp, báo cáo cầu nối giao dịch khác kỳ, bộ test và biên bản xác nhận của Finance cùng business owner. Khi hai góc nhìn được đặt tên và đối soát đúng, người dùng có thể phân biệt thời điểm hóa đơn được phát hành với thời điểm nghiệp vụ được ghi nhận vào sổ.
