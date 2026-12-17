# Khảo sát chất lượng dữ liệu và khả năng trích xuất từ hệ thống cũ

## 1. Mục tiêu và vị trí trong dự án triển khai ERP

Trong **ERP_IMPLEMENTATION**, khảo sát hiện trạng không chỉ nhằm biết doanh nghiệp đang dùng những phần mềm nào. Nhóm triển khai phải chứng minh dữ liệu hiện hữu có thể **lấy ra, hiểu đúng ý nghĩa, làm sạch, ánh xạ, nạp vào ERP và đối soát** mà vẫn duy trì được các quy trình kinh doanh. Công việc này bắt đầu trước khi chốt thiết kế di chuyển dữ liệu và phải liên tục cung cấp bằng chứng cho lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), tích hợp, phân quyền, kiểm thử liên phòng ban và kế hoạch chuyển đổi (*cutover*).

Hai câu hỏi cần trả lời riêng:

1. **Chất lượng dữ liệu hiện tại có đủ cho quy trình đích không?** Ví dụ mã hàng trùng, thiếu đơn vị tính, lô hàng không khớp hạn dùng hoặc công nợ không đối chiếu được sẽ gây sai giao dịch sau go-live.
2. **Có thể trích xuất chính xác, đầy đủ và đúng thời điểm không?** Một báo cáo trên màn hình có thể hiển thị đúng, nhưng tệp xuất ra thiếu cột, loại bỏ giao dịch đã hủy, giới hạn số dòng hoặc không chứa khóa liên kết. Ngược lại, có quyền đọc cơ sở dữ liệu không đảm bảo hiểu được mã trạng thái và quy tắc nghiệp vụ.

Sau bài học, người học có thể lập danh mục nguồn dữ liệu, định nghĩa tiêu chí chất lượng theo đối tượng, tổ chức kiểm tra dữ liệu (*data profiling*), khảo sát quyền và phương thức trích xuất, thực hiện thử nghiệm trích xuất có thể lặp lại, nhận diện lỗi và xác lập điều kiện bàn giao sang giai đoạn thiết kế di chuyển và kiểm thử ERP.

**Phạm vi bài học:** khảo sát và xác minh khả năng sẵn sàng của dữ liệu trong hệ thống cũ (*as-is*). Việc thiết kế pipeline chuyển đổi, tải dữ liệu đầy đủ và chạy cutover chính thức sẽ sử dụng các kết quả khảo sát này trong các bước triển khai tiếp theo.

## 2. Xác định dữ liệu cần khảo sát trước khi kiểm tra chất lượng

Không phải mọi bảng hoặc mọi bản ghi của hệ thống cũ đều cần đi vào ERP. Trước tiên, liên kết **quy trình nghiệp vụ → đối tượng dữ liệu → hệ thống nguồn → nhu cầu ở trạng thái đích**.

| Nhóm dữ liệu | Ví dụ trong doanh nghiệp phân phối | Điều phải biết ngay khi khảo sát |
|---|---|---|
| Dữ liệu chủ (*master data*) | Khách hàng, nhà cung cấp, mã hàng, đơn vị tính, kho, tài khoản kế toán. | Nguồn có thẩm quyền, khóa mã, quy tắc tạo/sửa, mức trùng lặp và trường bắt buộc của ERP. |
| Dữ liệu tham chiếu | Mã tỉnh/thành, thuế suất, loại giao dịch, nhóm hàng, danh mục ngân hàng. | Bộ mã nào là chuẩn, giá trị cũ nào đã ngừng dùng, cách ánh xạ sang danh mục ERP. |
| Giao dịch đang mở | Đơn mua chưa nhận đủ, đơn bán chưa giao, công nợ chưa tất toán, hàng đang chuyển kho. | Trạng thái tại thời điểm cắt dữ liệu, quan hệ cha–con, số lượng/giá trị còn lại và giao dịch phát sinh sau khi trích xuất. |
| Số dư tại thời điểm chuyển đổi | Tồn kho theo mã hàng–kho–vị trí–lô, số dư sổ cái, phải thu/phải trả. | Ngày khóa sổ, đơn vị tiền, số lẻ, chiều nợ/có và báo cáo chuẩn dùng để đối soát. |
| Lịch sử đã đóng | Đơn cũ, hóa đơn, chứng từ ghi sổ, lịch sử phê duyệt. | Có cần nạp vào ERP hay chỉ lưu tra cứu; thời hạn lưu, quyền đọc và khả năng liên kết với chứng từ mới. |
| Tài liệu đính kèm và chứng cứ | Hợp đồng, hóa đơn gốc, phiếu giao hàng, biên bản, file ảnh. | Tệp có thực sự xuất được, có liên kết tới bản ghi, đường dẫn có hết hạn và dung lượng bao nhiêu. |
| Nhật ký và dữ liệu kỹ thuật | Log tích hợp, dấu thời gian sửa, mã trạng thái nội bộ. | Những trường nào cần cho truy vết, tái chạy dữ liệu hoặc xác định thay đổi; những gì không được phép đưa sang ERP. |

Lập một **danh mục đối tượng dữ liệu** (*data inventory*) với ít nhất: mã đối tượng, mô tả nghiệp vụ, hệ thống nguồn, chủ dữ liệu, số lượng ước tính, khóa định danh, quan hệ phụ thuộc, quy tắc lọc, độ nhạy, chính sách lưu giữ, phương án đích và nguồn chứng cứ. Ví dụ, dữ liệu khách hàng có thể được tạo tại CRM nhưng hạn mức tín dụng do kế toán quản lý; kết luận về “nguồn chuẩn” có thể phải xác định đến từng trường chứ không chỉ toàn bộ bảng.

### 2.1. Ranh giới giữa dữ liệu di chuyển và dữ liệu tích hợp

Một đối tượng có thể cần **chuyển một lần** từ hệ thống cũ sang ERP, đồng thời **tiếp tục cập nhật** từ một hệ thống được giữ lại. Ví dụ, khách hàng hiện hữu được làm sạch và nạp vào ERP trước go-live, sau đó CRM tiếp tục gửi yêu cầu tạo khách hàng được phê duyệt. Khảo sát phải ghi rõ dữ liệu nào là ảnh chụp ban đầu (*initial load*) và dữ liệu nào là luồng đồng bộ trong tương lai; nếu bỏ qua, cả hai hệ thống có thể tạo hai mã khách hàng cho cùng một đối tác.

Không mặc định tất cả dữ liệu lịch sử phải chuyển. Quyết định lưu lịch sử ở kho tra cứu thay vì nạp vào ERP vẫn đòi hỏi kiểm tra khả năng xuất, tính toàn vẹn, quyền truy cập và khả năng truy xuất khi kiểm toán hoặc xử lý khiếu nại.

## 3. Lập hồ sơ hệ thống nguồn và điều kiện tiếp cận

Trước khi xin quyền truy vấn, cần xác định **hệ thống thực sự giữ dữ liệu gốc**. Một báo cáo xuất từ ứng dụng có thể chỉ là dữ liệu đã tổng hợp hoặc đã lọc; một bản sao báo cáo có thể chậm hơn giao dịch sản xuất nhiều giờ.

| Nhóm thông tin | Câu hỏi khảo sát | Bằng chứng cần thu thập |
|---|---|---|
| Hệ thống, phiên bản, chủ sở hữu | Ai quản trị ứng dụng? Nhà cung cấp còn hỗ trợ? Có môi trường thử nghiệm? | Danh mục ứng dụng, đầu mối nghiệp vụ/kỹ thuật, hợp đồng và thông tin phiên bản. |
| Cấu trúc nguồn | Có bảng hoặc API nào, khóa chính/khóa ngoại, quan hệ chứng từ, trường tính toán? | Từ điển dữ liệu, lược đồ, mô tả API, báo cáo nghiệp vụ đã kiểm chứng. |
| Phương thức truy cập | Xuất giao diện, truy vấn chỉ đọc, API, file theo lịch, bản sao dữ liệu hay dịch vụ từ nhà cung cấp? | Quyền được cấp, phương thức xác thực, giới hạn, yêu cầu phê duyệt. |
| Khối lượng và thời gian | Bao nhiêu dòng, dung lượng, tốc độ tăng, tải theo ngày, khoảng tạm ngừng cho phép? | Thống kê dung lượng, báo cáo giao dịch theo kỳ, kết quả thử đo. |
| Dấu mốc và thay đổi | Có `created_at`, `updated_at`, số phiên bản, nhật ký thay đổi, CDC hoặc dấu mốc giao dịch? | Giải thích ý nghĩa timestamp, cơ chế xóa/hủy và thử tái lập các thay đổi. |
| Định dạng và mã hóa | CSV/Excel/JSON/XML/SQL dump; dấu phân cách, Unicode, số thập phân, đơn vị và múi giờ? | Tệp mẫu, mẫu dữ liệu đã ẩn danh và quy tắc giải mã. |
| Kiểm soát an toàn | Dữ liệu cá nhân, dữ liệu tài chính, khóa bí mật, hạn chế xuất ra ngoài, nơi lưu tệp? | Phân loại dữ liệu, ma trận quyền và quy trình truyền/lưu/xóa an toàn. |
| Phụ thuộc vận hành | Khi xuất dữ liệu có khóa bảng hoặc làm chậm giao dịch không? Có chi phí dịch vụ xuất dữ liệu? | Kế hoạch thử trong khung giờ an toàn, kết quả đo ảnh hưởng, xác nhận nhà cung cấp. |

**Chủ dữ liệu nghiệp vụ** xác nhận ý nghĩa và khả năng sử dụng; **quản trị hệ thống nguồn** xác nhận nơi lưu và cách xuất; **đội tích hợp/di chuyển dữ liệu** đánh giá công cụ, khối lượng và tính lặp lại; **bảo mật** kiểm soát quyền; **tài chính, kho, mua hàng, bán hàng** ký nhận đối soát theo phần nghiệp vụ. Không để duy nhất nhà cung cấp hoặc đội CNTT kết luận rằng dữ liệu đã “sạch”.

## 4. Đo lường chất lượng dữ liệu theo tiêu chí có thể kiểm chứng

Chất lượng dữ liệu phải được đánh giá trong **ngữ cảnh nghiệp vụ và yêu cầu ERP đích**. Một địa chỉ giao hàng thiếu số điện thoại có thể là vấn đề vận hành với một kênh giao nhận, nhưng không phải mọi dữ liệu không bắt buộc đều là lỗi. Cần định nghĩa tập bản ghi áp dụng, trường bắt buộc, quy tắc hợp lệ và ngưỡng chấp nhận trước khi tính tỷ lệ.

| Chiều chất lượng | Ý nghĩa | Ví dụ phép kiểm |
|---|---|---|
| **Đầy đủ (*completeness*)** | Trường bắt buộc hoặc bản ghi yêu cầu có tồn tại đủ. | Tỷ lệ mã hàng có đơn vị tính hợp lệ; số đơn hàng đủ dòng và thông tin thuế. |
| **Duy nhất (*uniqueness*)** | Đối tượng phải định danh được không bị nhân bản trái quy tắc. | Mã khách hàng trùng; trùng tổ hợp `hệ thống + mã chứng từ + dòng`. |
| **Hợp lệ (*validity*)** | Giá trị tuân thủ kiểu, miền giá trị và quy tắc biểu diễn. | Định dạng ngày, tiền tệ, mã đơn vị tính thuộc danh mục, số lượng theo quy tắc nghiệp vụ. |
| **Nhất quán (*consistency*)** | Các bảng hoặc hệ thống liên quan phản ánh quy tắc tương thích. | Công nợ theo khách hàng khớp sổ phụ; trạng thái đơn ở nguồn và báo cáo không mâu thuẫn. |
| **Chính xác (*accuracy*)** | Dữ liệu phản ánh đúng thực tế kinh doanh có thể kiểm chứng. | Tồn kho theo lô đối chiếu kiểm kê; thông tin tài khoản ngân hàng xác nhận theo quy trình. |
| **Toàn vẹn tham chiếu (*referential integrity*)** | Quan hệ cha–con và liên kết dữ liệu còn đầy đủ. | Dòng đơn hàng luôn có đơn cha; tồn theo kho tham chiếu mã kho còn hiệu lực. |
| **Kịp thời (*timeliness*)** | Dữ liệu đủ mới tại thời điểm sử dụng/chuyển đổi. | Bản xuất chứa mọi thay đổi đến dấu mốc chốt; không bỏ sót giao dịch sau snapshot. |
| **Khả năng truy vết (*traceability*)** | Có thể xác định nguồn, cách biến đổi và kết quả kiểm tra. | Một số dư ERP truy ngược được nguồn, mã cũ, bản trích xuất và biên bản đối soát. |

Không dùng một điểm “chất lượng tổng” che lỗi trọng yếu. Một tỷ lệ trùng thấp ở danh mục hàng không bù được việc **100% giao dịch tồn kho cần số lô nhưng hàng nghìn dòng không có lô**. Báo cáo phải trình bày theo đối tượng, trường, mức độ ảnh hưởng, quy tắc và chủ xử lý.

### 4.1. Đặt mẫu số và định nghĩa lỗi rõ ràng

Các công thức tham khảo:

```text
Tỷ lệ trường bắt buộc đầy đủ (%)
  = số bản ghi có trường hợp lệ về sự hiện diện / số bản ghi cần trường đó × 100

Tỷ lệ hợp lệ (%)
  = số bản ghi vượt qua quy tắc hợp lệ / số bản ghi thuộc phạm vi quy tắc × 100

Số dòng mã trùng vượt mức
  = số dòng có mã không rỗng − số mã phân biệt không rỗng

Tỷ lệ dòng trùng vượt mức (%)
  = số dòng mã trùng vượt mức / số dòng có mã không rỗng × 100

Tỷ lệ tham chiếu mồ côi (%)
  = số dòng con không tìm được cha hợp lệ / số dòng con yêu cầu cha × 100
```

**Cách định nghĩa tỷ lệ trùng có nhiều lựa chọn.** Chẳng hạn, hai dòng cùng một mã tạo thành *một dòng vượt mức* khi chỉ được giữ một dòng chuẩn, nhưng *hai dòng nằm trong nhóm trùng* nếu đếm tất cả dòng bị ảnh hưởng. Phải chọn cách đo, ghi rõ tên phép đo và giữ nhất quán qua các vòng khảo sát. Với khóa rỗng, ghi lỗi thiếu mã riêng, không trộn vào mẫu số của phép đếm trùng mã không rỗng.

### 4.2. Đánh giá theo dữ liệu thực và ngữ nghĩa nghiệp vụ

Ngoài thống kê rỗng/trùng, cần kiểm tra các lỗi khó thấy hơn:

- **Mã có số 0 đầu:** khách hàng `000128` khác chuỗi `128` nếu mã được định nghĩa dạng ký tự; Excel hoặc phép ép kiểu số có thể làm mất số 0.
- **Đơn vị và quy đổi:** số lượng `12` có thể là *thùng* chứ không phải *chiếc*; một thùng có thể có quy cách khác nhau theo sản phẩm.
- **Tiền tệ, dấu và số lẻ:** số tiền âm có thể là bút toán đảo hoặc giá trị cần điều chỉnh; dùng decimal phù hợp để không mất số lẻ hoặc đổi dấu.
- **Múi giờ và lịch:** `2026-12-15 00:30` không thể giải thích chính xác nếu không biết múi giờ nguồn và ý nghĩa thời điểm tạo/ghi sổ.
- **Giá trị mặc định:** ngày `1900-01-01`, mã `UNKNOWN`, số điện thoại `000000` có thể là dấu thiếu dữ liệu bị che bởi giá trị hợp lệ về kiểu.
- **Trạng thái nghiệp vụ:** mã `C`, `H`, `X` có thể được hiểu khác nhau giữa hệ thống; cần người nghiệp vụ giải nghĩa trước khi lọc.
- **Quan hệ nhiều bảng:** đơn hàng, dòng đơn, giao hàng, hóa đơn và thanh toán phải giữ được khóa liên kết và thứ tự trạng thái.
- **Bản ghi ngừng dùng:** không tự xóa mã hàng ngừng bán nếu còn tồn, chứng từ mở hoặc yêu cầu tra cứu lịch sử.

## 5. Quy trình khảo sát chất lượng dữ liệu có thể lặp lại

### Bước 1 – Chốt quy tắc nghiệp vụ và phạm vi kiểm tra

Với từng đối tượng, tổ chức buổi làm việc ngắn giữa chủ dữ liệu, người dùng và chuyên gia ERP để xác định: bản ghi cần chuyển, trường bắt buộc, tập mã hợp lệ, quy tắc trùng, quan hệ cần giữ, kỳ số liệu và chứng cứ chuẩn để đối soát. Mọi ngoại lệ phải được ghi nhận. Ví dụ, thiếu mã số thuế có thể chấp nhận cho khách hàng cá nhân tùy quy định và quy trình; không nên chấm lỗi cho toàn bộ khách hàng khi dữ liệu đó không bắt buộc trong tình huống tương ứng.

### Bước 2 – Lấy mẫu có kiểm soát để hiểu cấu trúc

Yêu cầu **tệp mẫu hoặc truy vấn chỉ đọc** trên môi trường/nguồn được phê duyệt. Mẫu cần bao gồm các tình huống bình thường và ngoại lệ: mới–cũ, đang hoạt động–ngừng hoạt động, nhiều chi nhánh, đơn có nhiều dòng, đã hủy, đã trả hàng, bút toán điều chỉnh và giao dịch qua nhiều hệ thống. Một mẫu ngẫu nhiên đơn thuần có thể bỏ sót trường hợp hiếm nhưng có tác động lớn.

Kiểm tra chính sách sử dụng dữ liệu trước khi chuyển mẫu sang môi trường khác. Nếu cần dùng trong phát triển hoặc trao đổi với bên thứ ba, có thể ẩn danh, giả danh hoặc dùng dữ liệu tổng hợp theo yêu cầu bảo mật; phải bảo đảm cách xử lý không làm hỏng những quy tắc nghiệp vụ cần thử.

### Bước 3 – Chạy thống kê trên toàn bộ tập phù hợp

Khi hệ thống cho phép, tiến hành *profiling* toàn bộ tập bản ghi đúng kỳ, kết hợp phép lấy mẫu phân tầng cho kiểm tra thủ công chuyên sâu. Các chỉ tiêu gồm số dòng, min/max, phân bố giá trị, rỗng, trùng, độ dài, giá trị ngoài miền, quan hệ cha–con, sai lệch giữa báo cáo và nguồn. Cần ghi thời điểm chụp số liệu để tránh kết luận sai khi dữ liệu đang thay đổi.

Ví dụ SQL **minh họa** cho bảng khách hàng trong một bản sao dữ liệu được phê duyệt:

```sql
-- Tên bảng/cột và hàm chuỗi cần điều chỉnh cho hệ quản trị thực tế.
-- Chạy với quyền chỉ đọc, trong khung giờ được phép và sau khi duyệt phạm vi.
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN customer_code IS NULL
                 OR TRIM(customer_code) = '' THEN 1 ELSE 0 END)
        AS missing_customer_code,
    COUNT(DISTINCT CASE
        WHEN customer_code IS NOT NULL AND TRIM(customer_code) <> ''
        THEN TRIM(customer_code)
        ELSE NULL END) AS distinct_nonempty_codes,
    SUM(CASE WHEN customer_name IS NULL
                 OR TRIM(customer_name) = '' THEN 1 ELSE 0 END)
        AS missing_customer_name
FROM legacy_customer;
```

Kết quả trên **chưa đủ** để quyết định xóa hoặc gộp khách hàng. Chuẩn hóa khoảng trắng và chữ hoa/thường có thể cần quy tắc riêng; `COUNT(DISTINCT ...)` không phát hiện các bản ghi khác mã nhưng cùng một pháp nhân hoặc khách hàng. Các phép đo chi tiết phải được giải thích bởi người quản trị dữ liệu và chủ quy trình.

### Bước 4 – Ghi vấn đề và phân loại mức độ ảnh hưởng

Mỗi vấn đề chất lượng cần có mã, nguồn, đối tượng, quy tắc bị vi phạm, số dòng ảnh hưởng, ví dụ đã bảo vệ dữ liệu, hậu quả nghiệp vụ, chủ xử lý, nguyên nhân, hành động dự kiến, hạn chốt và cách kiểm tra lại. Phân loại điển hình:

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| **Chặn chuyển đổi** | Số dư mở không khớp, thiếu khóa liên kết chứng từ, không xác định được hàng tồn theo lô bắt buộc. | Xử lý và đối soát trước khi nạp chính thức; có quyết định dừng/chuyển lùi nếu chưa đạt. |
| **Cao** | Mã khách hàng trùng có công nợ, đơn mở thiếu địa chỉ giao hoặc quy đổi đơn vị chưa xác định. | Chủ dữ liệu phải phê duyệt phương án và thử nghiệm lại trước UAT/cutover. |
| **Trung bình** | Thiếu trường báo cáo không bắt buộc trong go-live, dữ liệu có thể bổ sung có kiểm soát. | Có kế hoạch sửa, người chịu trách nhiệm và giới hạn rủi ro được chấp nhận. |
| **Thấp** | Chuẩn hóa chữ hoa/chữ thường, trình bày mô tả không ảnh hưởng hạch toán hoặc luồng nghiệp vụ. | Sửa theo lô nếu an toàn và kiểm tra tác động tới ánh xạ tìm kiếm. |

Mức độ phải dựa trên quy trình và quyền kiểm soát của doanh nghiệp, không phân loại chỉ theo phần trăm lỗi. Một dòng số dư lớn có thể nguy hiểm hơn hàng nghìn dòng mô tả thiếu dấu.

### Bước 5 – Xử lý tại nguồn, ở vùng trung gian hay theo quyết định nghiệp vụ

Ưu tiên sửa **tại nguồn có thẩm quyền** khi còn thời gian và cách sửa không phá vỡ chứng từ; điều này giúp bản xuất kế tiếp và các hệ thống còn tích hợp cùng nhận dữ liệu đúng. Nếu hệ thống cũ không cho sửa, có thể áp dụng quy tắc trong **vùng dữ liệu trung gian (*staging*)** với bảng ánh xạ được phê duyệt, lưu giá trị cũ, giá trị mới, lý do và người duyệt. Không âm thầm viết lại lịch sử hạch toán đã khóa hoặc tự chọn một khách hàng “đúng” khi tồn tại hai mã có công nợ chưa được hợp nhất.

Sau sửa, chạy lại chính phép kiểm với cùng định nghĩa, ghi chỉ tiêu trước/sau và các ngoại lệ được chấp nhận. Một lỗi chỉ được đóng khi có bằng chứng đã khắc phục hoặc có quyết định xử lý rủi ro được người có thẩm quyền phê duyệt.

## 6. Khảo sát khả năng trích xuất: có dữ liệu chưa đủ, phải lấy ra được

Các phương thức trích xuất có lợi thế và giới hạn khác nhau. Cần xác minh trên đúng hệ thống và phiên bản, thay vì giả định rằng nhà cung cấp nào cũng hỗ trợ đầy đủ API hoặc truy vấn cơ sở dữ liệu.

| Phương thức | Khi phù hợp | Rủi ro và điểm cần thử |
|---|---|---|
| **Xuất từ chức năng ứng dụng** (CSV, XLSX, XML) | Tập dữ liệu vừa và cấu trúc báo cáo đã được nghiệp vụ kiểm chứng. | Giới hạn dòng/cột, tự động định dạng số và ngày, thiếu mã nội bộ, bộ lọc ngầm, thao tác thủ công khó lặp. |
| **Truy vấn DB chỉ đọc / bản sao** | Có quyền hợp lệ và tài liệu lược đồ; cần tập dữ liệu chi tiết hoặc khối lượng lớn. | Tải lên hệ thống nguồn, bảng nghiệp vụ phức tạp, dữ liệu chưa commit, các cột được mã hóa, rủi ro lộ thông tin. |
| **API được nhà cung cấp hỗ trợ** | Cần dữ liệu theo đối tượng, lặp theo lịch và kiểm soát định dạng/phiên bản. | Phân trang, giới hạn tốc độ, bản ghi bị ẩn do quyền, thay đổi schema, retry, API thiếu lịch sử hoặc thông tin phụ. |
| **File theo lịch / SFTP an toàn** | Nguồn có cơ chế batch ổn định và dễ giám sát. | Tệp không đầy đủ khi chuyển, tệp bị ghi đè, thứ tự gửi, trùng lặp, độ trễ và quy ước tên tệp. |
| **Sao lưu do nhà cung cấp bàn giao** | Chuyển dữ liệu khối lượng lớn hoặc lưu trữ lịch sử khi được phép. | Khả năng khôi phục, định dạng độc quyền, giấy phép, truy cập tệp đính kèm và bảo vệ khóa mã hóa. |
| **CDC / nhật ký thay đổi** (*change data capture*) | Cần đồng bộ thay đổi giữa lần tải toàn bộ và thời điểm cutover. | Khả năng đọc log, ghi nhận xóa, thứ tự thay đổi, lưu giữ nhật ký, tính đầy đủ và độ trễ. |

Một hệ thống có thể cần **nhiều phương thức**: dùng file xuất toàn bộ cho dữ liệu chủ ban đầu, API lấy trạng thái đơn mở, còn log thay đổi hoặc giao dịch delta để bắt kịp đến lúc khóa dữ liệu. Mỗi phương thức phải được kiểm chứng khả năng lặp lại và sự phù hợp với quyền truy cập, khung giờ hoạt động.

### 6.1. Danh sách kiểm tra cho thử trích xuất

1. **Đúng tập dữ liệu:** định nghĩa rõ điều kiện lọc, phạm vi pháp nhân/kho/kỳ kế toán và trạng thái; bản ghi đã đóng/hủy có được bao gồm theo yêu cầu không?
2. **Đủ trường:** có khóa chính, khóa ngoại, dấu thời gian, đơn vị tính, tiền tệ, trạng thái, thông tin dòng và mã tham chiếu cần cho ERP không?
3. **Đủ khối lượng:** có thể lấy mọi trang/tệp hay bị dừng ở ngưỡng? Số dòng và dung lượng có khớp báo cáo nguồn không?
4. **Đúng định dạng:** UTF-8/Unicode, ký tự tiếng Việt, giá trị rỗng, số 0 đầu mã, dấu phân cách, dấu thập phân, ngày và múi giờ còn nguyên không?
5. **Đúng thời điểm:** snapshot nhất quán, dấu mốc trích xuất và cách lấy những thay đổi phát sinh sau snapshot được kiểm soát không?
6. **Ảnh hưởng hệ thống:** thời gian chạy, tải CPU/IO, khóa dữ liệu, tắc hàng đợi hoặc chậm giao dịch trong khung vận hành thế nào?
7. **An toàn và truy vết:** người được quyền thực hiện, vị trí lưu, mã hóa, quyền đọc, nhật ký, kiểm tra tệp và quy trình xóa bản tạm ra sao?
8. **Lặp lại:** có thể trích xuất lại theo cùng quy tắc, kiểm tra kết quả và xử lý lỗi/truy xuất phần còn thiếu không?

**Bằng chứng “xuất được một file” chưa phải chứng minh năng lực trích xuất ở quy mô vận hành.** Phải thử cả số lượng thực, kỳ kế toán, luồng có nhiều bảng và giới hạn quyền. Khi chỉ có quyền xuất thủ công, tính thêm công vận hành, sai sót con người và thời gian thực hiện trong kế hoạch cutover.

## 7. Những lỗi kỹ thuật thường làm dữ liệu xuất ra khác dữ liệu nguồn

### 7.1. Giới hạn phân trang và bản ghi thay đổi trong lúc đọc

Một API trả 1.000 dòng mỗi trang cần được gọi đủ các trang và phát hiện trường hợp gọi lại trang cũ. Nếu bản ghi được thêm/xóa khi đang phân trang theo `offset`, có thể bị **bỏ sót hoặc lặp**. Khi được hỗ trợ, dùng snapshot cố định, token phân trang hoặc khóa sắp xếp ổn định; luôn chứng minh bằng thử nghiệm trên dữ liệu đang thay đổi. Ghi dấu mốc yêu cầu và cách xử lý lượt gọi thất bại.

### 7.2. Sai khác khi chuyển định dạng

CSV phải khai báo mã hóa, dấu phân cách, escape dấu ngoặc kép và cách biểu diễn dòng mới nằm trong trường văn bản. Cột mã `00125` phải giữ kiểu chuỗi. Số tiền không được làm tròn do chuyển float thiếu kiểm soát; ngày tháng không dùng định dạng mơ hồ như `05/06/26` nếu chưa xác định chuẩn ngày/tháng. Với bảng tính, không giả định Excel giữ đủ độ chính xác cho mọi mã định danh dài hoặc số lớn. Dữ liệu tiếng Việt có dấu cần kiểm tra sau khi đọc lại, không chỉ sau khi xuất.

### 7.3. Phân biệt `NULL`, rỗng và mặc định

`NULL`, chuỗi rỗng, dấu cách và mã giả `N/A` có thể mang ý nghĩa khác nhau. Khi chuyển đổi, cần quy định trường nào được để trống, trường nào phải báo lỗi và trường nào được suy ra từ thông tin đã phê duyệt. Không thay một mã số thuế, tài khoản ngân hàng hoặc ngày sinh thiếu bằng giá trị “đại diện” chỉ để vượt qua ràng buộc của ERP.

### 7.4. Biến động số liệu và thời điểm chốt

Báo cáo nguồn chạy lúc 16:00 và file trích xuất lúc 17:00 có thể có số dòng khác nhau vì giao dịch phát sinh trong một giờ. So sánh phải dùng **cùng thời điểm tham chiếu** hoặc bảng delta giải thích phần chênh. Một snapshot nhất quán (cơ sở dữ liệu hoặc cơ chế nhà cung cấp hỗ trợ) giúp lấy các bảng liên quan cùng trạng thái logic; nếu không có, cần chiến lược ghi lại thay đổi và đối soát theo mốc. Không tùy tiện khóa toàn bộ hệ thống đang phục vụ khách hàng khi chưa có phê duyệt thời gian gián đoạn.

## 8. Thiết kế bằng chứng trích xuất, đối soát và khả năng chạy lại

Sau mỗi lượt thử, tạo **nhật ký trích xuất (*extraction manifest*)**. Nhật ký không chứa mật khẩu, token hay dữ liệu nhạy cảm thô, nhưng phải đủ để lần lại nguồn và chứng minh tệp không bị thay đổi ngoài quy trình:

```json
{
  "extractId": "EXT-CUSTOMER-001",
  "sourceSystem": "LEGACY_CRM",
  "object": "customer",
  "sourceSnapshotAt": "2026-12-15T20:00:00+07:00",
  "filterVersion": "customer-scope-v1",
  "schemaVersion": "v1",
  "rowCount": 8000,
  "files": ["customer-part-001.csv"],
  "checksumAlgorithm": "SHA-256",
  "checksum": "gia-tri-hash-thuc-te-duoc-cong-cu-ghi-khi-xuat",
  "requestedBy": "data-migration-team",
  "verification": "pending-business-reconciliation"
}
```

Đây là mẫu minh họa; trường `checksum` phải được điền bằng giá trị **hash thực tế của tệp**, không chép chuỗi ví dụ. Hash giúp phát hiện tệp bị thay đổi, nhưng **không** chứng minh đã xuất đủ bản ghi hoặc dữ liệu đúng về nghiệp vụ. Cần kèm số bản ghi, điều kiện lọc, tổng kiểm soát và biên bản xác nhận.

### 8.1. Các tầng đối soát

| Tầng | Điều cần so | Ví dụ |
|---|---|---|
| **Cấu trúc** | Tệp đầy đủ, đúng tên cột, phiên bản schema, mã hóa và kiểu dữ liệu. | Cột mã kho không bị bỏ; mã hàng có số 0 đầu vẫn đúng. |
| **Khối lượng** | Số dòng theo đối tượng, trạng thái, pháp nhân, kho và kỳ. | Số đơn còn mở ở nguồn bằng số đơn đã xuất theo cùng mốc. |
| **Khóa và quan hệ** | Không mất khóa, không nhân bản ngoài quy tắc, bản ghi con liên kết đúng cha. | Mọi dòng nhập hàng tham chiếu phiếu nhập và mã nhà cung cấp hợp lệ. |
| **Giá trị nghiệp vụ** | Tổng tiền, số dư, số lượng, số lô hoặc đối tượng khác ở cùng điểm chốt. | Công nợ theo khách hàng và tiền tệ khớp báo cáo chuẩn; tồn theo SKU–kho–lô khớp kiểm kê. |
| **Ngữ nghĩa và lịch sử** | Trạng thái, đơn vị, dấu, thời gian và chứng từ đính kèm được hiểu đúng. | Giao dịch hủy không được nhập như đơn đang mở. |
| **Delta/cutover** | Thay đổi sau lần trích xuất đầu đã được bổ sung, không mất hoặc lặp. | Đơn mới/đơn sửa trong thời gian chuyển đổi được lấy đúng một lần theo quy tắc. |

Đối với số dư tài chính và tồn kho trọng yếu, mục tiêu thông thường là **khớp sau khi xử lý các điều chỉnh có phê duyệt**, theo chi tiết đủ cho nghiệp vụ. Không chấp nhận “khớp tổng” nếu chênh lệch giữa các khách hàng, kho, lô hoặc loại tiền đã triệt tiêu lẫn nhau. Ngưỡng chấp nhận, mức làm tròn và ngoại lệ phải được chủ dữ liệu và bộ phận kiểm soát thống nhất trước khi chạy kiểm tra.

### 8.2. Truy vết đầu cuối từ hệ thống cũ sang ERP

Một chuỗi chứng cứ điển hình:

```mermaid
flowchart LR
    S[Hệ thống cũ / báo cáo chốt] --> E[Tệp trích xuất + manifest]
    E --> P[Profiling / phát hiện lỗi]
    P --> M[Ánh xạ và staging đã duyệt]
    M --> T[Nạp thử ERP]
    T --> R[Đối soát số dòng, khóa và giá trị]
    R --> A[Chủ dữ liệu xác nhận hoặc mở lỗi]
    A -->|Lỗi cần xử lý| P
```

Luồng này được dùng trong giai đoạn khảo sát để thử trên một tập đại diện, chưa phải chỉ dẫn chạy hệ thống production. Mỗi bản ghi lỗi nên truy ngược được tới hệ thống, khóa nguồn, thời điểm trích xuất, quy tắc làm sạch/ánh xạ và lần nạp thử. Nếu hệ thống đích cấp mã mới, cần bảng đối chiếu `sourceSystem + sourceKey ↔ erpKey` để chống trùng và hỗ trợ đối soát.

## 9. Đánh giá năng lực trích xuất với khối lượng thực và cửa sổ chuyển đổi

Một cách xuất dữ liệu có thể hoạt động tốt với 1.000 bản ghi nhưng không đáp ứng cửa sổ cutover khi cần trích xuất hàng triệu dòng. Cần đo **thời gian và độ ổn định** cho quá trình xuất, chuyển tệp, kiểm tra, biến đổi, nạp thử và đối soát; không lấy riêng tốc độ xuất để kết luận đủ thời gian go-live.

Giả sử hệ thống kế toán cũ có **3,2 triệu dòng giao dịch lịch sử**. Một thử nghiệm trong khung được phê duyệt đạt **200.000 dòng/phút** trong giai đoạn xuất tệp. Khi giả định tốc độ không đổi, thời gian xuất lý thuyết là:

```text
3.200.000 dòng / 200.000 dòng/phút = 16 phút
```

Con số **16 phút** chỉ phản ánh bước xuất trong giả định; phải cộng thời gian tạo snapshot, kết nối, phân trang, chuyển tệp, kiểm tra hash, xử lý lỗi, chuẩn hóa dữ liệu, nạp và đối soát. Thử ở mức quy mô và cấu trúc thực tế, đo nhiều lần nếu hiệu năng dao động, có dự phòng cho việc chạy lại. Nếu hệ thống nguồn còn hoạt động, cần kiểm chứng ảnh hưởng tới giao dịch production và phối hợp thời gian với chủ vận hành.

### 9.1. Full extract, delta extract và thời điểm khóa

Một kế hoạch trích xuất thường có ba mốc:

1. **Lần xuất toàn bộ ban đầu (*full extract*):** dùng để khảo sát, kiểm tra quy tắc và nạp thử. Dữ liệu có thể tiếp tục thay đổi sau mốc này.
2. **Các đợt xuất thay đổi (*delta extract*):** lấy bản ghi tạo mới, sửa, hủy/xóa theo cơ chế tin cậy, ghi dấu mốc từ–đến và kiểm tra không mất khoảng thời gian.
3. **Chốt dữ liệu trước go-live:** hạn chế/khóa các giao dịch được quy định, lấy delta cuối, đối soát và xác định thời điểm mở ERP cho giao dịch mới.

Không thể mặc nhiên dùng `updated_at > last_run` mà coi như đủ. Cần kiểm tra đồng hồ nguồn, thời điểm commit so với thời điểm cập nhật, trường hợp xóa vật lý, thay đổi từ bảng con và bản ghi đến muộn. Chiến lược watermark có thể dùng vùng thời gian chồng lắp và khóa chống trùng, hoặc dùng change log/CDC của hệ thống đã thử nghiệm. Dù chọn cách nào, phải có cách **khôi phục sau thất bại** và chạy lại theo cùng định danh mà không tạo giao dịch kép.

### 9.2. Điều kiện khả thi để chấp nhận một phương thức xuất

Một phương thức chỉ được đưa vào kế hoạch chính thức sau khi chứng minh: có quyền và giấy phép sử dụng; nhà cung cấp hỗ trợ phương pháp hoặc chấp thuận trách nhiệm; xuất đủ dữ liệu và khóa; biết xử lý sự kiện xóa/hủy; có tốc độ phù hợp cửa sổ; không gây gián đoạn vượt ngưỡng; trích xuất có thể chạy lại; có cơ chế bảo vệ và xóa dữ liệu tạm; các tổng đối soát được chủ nghiệp vụ xác nhận.

Nếu một phần chưa chứng minh được, đánh dấu **chưa xác minh** kèm người xử lý và thời hạn. Không chuyển rủi ro chưa giải quyết thành một giả định ngầm trong kế hoạch cutover.

## 10. An toàn thông tin và phân quyền khi khảo sát

Khảo sát dữ liệu hiện trạng thường tiếp xúc với dữ liệu khách hàng, nhân sự, tài khoản ngân hàng, giá mua, thông tin hợp đồng và chứng từ tài chính. Cách làm phải thống nhất với chính sách bảo mật, nghĩa vụ pháp lý áp dụng và hợp đồng nhà cung cấp.

Nguyên tắc thực hành:

- **Quyền tối thiểu và chỉ đọc:** cấp đúng bảng, đối tượng, kỳ dữ liệu và thời hạn cần khảo sát; không cấp tài khoản quản trị chung cho người chỉ cần xem dữ liệu.
- **Tách môi trường:** ưu tiên bản sao hoặc môi trường khảo sát được kiểm soát khi cần chạy truy vấn thống kê tốn tài nguyên; không thực hiện thao tác sửa dữ liệu trên production để “làm sạch nhanh”.
- **Giới hạn dữ liệu:** chỉ xuất trường và bản ghi phục vụ mục tiêu khảo sát; nếu cần đưa dữ liệu vào môi trường thử, thực hiện che/giả danh theo quy định và kiểm tra khả năng thử nghiệp vụ.
- **Bảo vệ trong truyền và lưu:** truyền qua kênh được phép, mã hóa phù hợp, hạn chế quyền đọc tệp, tránh gửi file chứa PII qua kênh không được phê duyệt.
- **Nhật ký và thời hạn lưu:** ghi ai xuất, khi nào, lý do, ở đâu và khi nào xóa bản tạm; quản lý khóa/token ở hệ thống quản lý bí mật, không ghi trong script hay manifest.
- **Kiểm soát đơn vị thứ ba:** nhà cung cấp ERP hoặc bên tích hợp chỉ được truy cập phạm vi và thời hạn đã thỏa thuận, có trách nhiệm xử lý dữ liệu và bàn giao/xóa theo hợp đồng.

Đối với tài khoản ngân hàng, danh tính cá nhân và thông tin nhạy cảm, báo cáo profiling nên ưu tiên **số đếm, tỷ lệ và mẫu đã che** thay cho danh sách giá trị đầy đủ. Khi cần xem trường hợp gốc để xử lý lỗi, chỉ người được ủy quyền mới mở đúng bản ghi liên quan.

## 11. Ví dụ: khảo sát khách hàng và tồn kho trước triển khai ERP

Một doanh nghiệp phân phối chuẩn bị triển khai ERP cho tài chính, mua hàng, bán hàng và kho. CRM cũ cung cấp danh mục khách hàng; WMS cũ quản lý tồn theo lô; phần mềm kế toán cũ cung cấp số dư phải thu. Nhóm dự án thống nhất khảo sát snapshot cùng mốc và đánh giá bằng chứng trích xuất. **Mọi số liệu dưới đây chỉ để minh họa cách làm**.

### 11.1. Kết quả profiling danh mục khách hàng

Tập nguồn CRM có **8.000 dòng khách hàng**, tất cả đều có `customer_code` không rỗng; sau khi áp dụng quy tắc chuẩn mã đã được chủ dữ liệu xác nhận có **7.925 mã phân biệt**. Có **120 dòng thiếu tên khách hàng**, trường này bắt buộc cho các bản ghi thuộc phạm vi chuyển. Kết quả:

| Chỉ tiêu | Phép tính | Kết quả | Ý nghĩa |
|---|---|---|---|
| Tỷ lệ có tên | (8.000 − 120) / 8.000 × 100 | **98,5%** | Cần xử lý 120 dòng thiếu tên, kiểm tra chúng có giao dịch mở không. |
| Số dòng mã trùng vượt mức | 8.000 − 7.925 | **75 dòng** | Sau khi giữ một dòng đại diện cho mỗi mã, còn 75 dòng vượt mức; chưa kết luận được cách gộp. |
| Tỷ lệ dòng mã trùng vượt mức | 75 / 8.000 × 100 | **0,9375%** | Cần phân tích danh sách nhóm mã trùng và công nợ liên quan. |

Không cộng **120 + 75** thành “195 khách hàng lỗi” vì tập thiếu tên và tập mã trùng có thể giao nhau, một khách hàng còn có thể tồn tại nhiều dòng. Quyết định sửa phải dựa trên **khóa và quan hệ nghiệp vụ**: với mã có công nợ hoặc đơn mở, việc gộp cần làm rõ mã đích và cách giữ tham chiếu chứng từ.

### 11.2. Kết quả thử xuất tồn kho

WMS hiển thị 4.800 đơn vị tồn theo các tổ hợp mã hàng–kho–vị trí–lô tại thời điểm khóa thử. File trích xuất ở **cùng snapshot** chỉ có 4.795 đơn vị; thiếu **5 đơn vị**. Bản xuất còn thiếu mã lô cho một nhóm dòng bắt buộc phải theo dõi hạn dùng. Số lượng tổng thiếu là dấu hiệu lỗi, nhưng ngay cả khi tổng đạt 4.800 vẫn chưa thể nghiệm thu nếu số lượng bị chuyển nhầm giữa các lô.

Hướng khảo sát:

1. Xác minh hai tập dữ liệu dùng cùng bộ lọc trạng thái và cùng thời điểm, chưa lẫn hàng đang chuyển kho hay giao dịch giữ hàng.
2. Đối chiếu tồn theo tổ hợp `sku + warehouse + bin + lot + unit`, kèm quy tắc quy đổi đơn vị.
3. Kiểm tra giao diện xuất có tự loại bản ghi âm, bản ghi chờ kiểm kê hoặc lô hết hạn không.
4. Làm rõ nguồn lưu mã lô, khóa tham chiếu và cách lấy tất cả dữ liệu bắt buộc.
5. Chạy lại trích xuất và ghi bằng chứng khớp chi tiết; chỉ sau đó mới đánh giá khả năng nạp thử ERP.

### 11.3. Kết quả thử xuất công nợ

Báo cáo công nợ mở ở hệ thống kế toán có tổng **12.450 triệu VND** tại cùng ngày và mốc khóa. File xuất thử cho cùng phạm vi ghi **12.438 triệu VND**, chênh **12 triệu VND**. Nhóm tài chính không được “điều chỉnh cho khớp” trực tiếp vào bảng trung gian. Cần xác minh phiếu điều chỉnh, công nợ theo từng khách hàng và loại tiền, xử lý chứng từ hủy/đảo, quy tắc làm tròn và mốc ghi sổ. Mọi điều chỉnh phải có phê duyệt và giữ dấu vết. Đây là lỗi **chặn nghiệm thu số dư** cho đến khi đã giải thích và đối soát hợp lệ.

### 11.4. Ma trận quyết định sau khảo sát

| Đối tượng | Tình trạng | Việc phải làm | Chủ xác nhận | Bằng chứng để chuyển bước |
|---|---|---|---|---|
| Khách hàng | Chưa sẵn sàng nạp chính thức | Xử lý thiếu tên, nhóm mã trùng; thống nhất mã nguồn–mã ERP và quy tắc không tạo trùng. | Chủ dữ liệu khách hàng và tài chính nếu liên quan công nợ. | Báo cáo profiling sau sửa, bảng ánh xạ được duyệt, thử nạp và kiểm tra khóa. |
| Tồn kho theo lô | Chưa đạt do lệch 5 đơn vị và thiếu mã lô | Kiểm tra cách trích xuất, khóa và trạng thái; xuất lại theo snapshot, đối soát chi tiết. | Trưởng kho và kiểm soát tồn. | Tổng và chi tiết theo mã hàng–kho–vị trí–lô đạt mức được phê duyệt. |
| Công nợ mở | Chưa đạt do lệch 12 triệu VND | Phân tích dòng chênh, điều chỉnh có chứng từ, trích xuất lại và đối chiếu theo khách hàng/tiền tệ. | Kế toán trưởng. | Biên bản đối soát số dư được ký, ghi rõ ngoại lệ đã giải quyết. |

Điểm mấu chốt: kết quả khảo sát **không chỉ là một tỷ lệ chất lượng** mà là các vấn đề có người chịu trách nhiệm, phương án sửa, mốc hoàn thành và bằng chứng xác nhận trước khi thiết kế tải chính thức.

## 12. Sổ vấn đề và mẫu bàn giao cho bước thiết kế di chuyển

Mỗi phát hiện từ khảo sát nên nằm trong một **sổ vấn đề dữ liệu** (*data issue register*) và được liên kết với đối tượng trong **sổ kiểm kê dữ liệu**. Ví dụ một dòng vấn đề:

| Trường | Giá trị minh họa |
|---|---|
| Issue ID | DQ-INV-014 |
| Nguồn / đối tượng | WMS cũ / tồn kho theo lô |
| Quy tắc | Dòng tồn có hạn dùng phải có mã lô hợp lệ và tham chiếu mã hàng–kho–vị trí. |
| Bằng chứng | Trích xuất `EXT-INV-003`, snapshot thử, danh sách mẫu đã che, chênh 5 đơn vị. |
| Tác động | Rủi ro tồn kho sai theo lô, gây lỗi xuất kho và truy vết. |
| Mức ưu tiên | Chặn chuyển đổi nếu chưa được xử lý trước lần nạp chính thức. |
| Chủ xử lý | Quản trị WMS và trưởng kho, phối hợp nhóm dữ liệu. |
| Hành động | Kiểm tra bộ lọc xuất, bổ sung trường và chạy đối soát lại. |
| Hạn xử lý / trạng thái | Hạn do kế hoạch UAT/cutover ấn định; trạng thái đang mở. |
| Điều kiện đóng | Chủ kho ký nhận khớp tồn theo lô và không còn trường hợp thiếu lô bắt buộc. |

Khi kết thúc khảo sát, nhóm dữ liệu phải bàn giao ít nhất:

1. **Data inventory và data dictionary:** hệ thống nguồn, đối tượng, trường, khóa, định nghĩa, kiểu, số lượng và nơi có thẩm quyền.
2. **Báo cáo profiling:** quy tắc đo, mẫu số, ngày chụp dữ liệu, tỷ lệ lỗi, mức ảnh hưởng, số lượng bản ghi, ví dụ và hạn chế đo.
3. **Extraction feasibility report:** phương thức xuất, quyền truy cập, giới hạn, kết quả thử, thời gian/dung lượng, cách xử lý full/delta, chi phí và rủi ro.
4. **Tài liệu trích xuất mẫu:** bộ lọc, schema, manifest, thống kê, checksum thực tế, tệp đã được bảo vệ và kết quả kiểm tra đọc lại.
5. **Sổ vấn đề và kế hoạch làm sạch:** người chịu trách nhiệm, cách xử lý tại nguồn/staging, quyết định ngoại lệ và lần kiểm tra lại.
6. **Kế hoạch đối soát:** khóa đối chiếu, chỉ tiêu kiểm soát, báo cáo chuẩn, ngưỡng và bên ký nhận cho từng tập dữ liệu.
7. **Ràng buộc bàn giao:** giả định về cửa sổ cutover, khả năng delta, lưu lịch sử, phân quyền, tích hợp, cấp quyền trích xuất và các điểm chưa được xác minh.

Nhóm thiết kế di chuyển sẽ sử dụng các đầu ra này để xây dựng quy tắc ánh xạ, phân tách các đợt nạp, chuẩn bị kiểm thử và đối chiếu sau nạp. Quyết định sử dụng dữ liệu nào phải được thống nhất với chủ quy trình và người có thẩm quyền, không chỉ từ phía đội kỹ thuật.

## 13. Tiêu chí kết thúc khảo sát và điều kiện chuyển sang di chuyển dữ liệu

Không phải khảo sát nào cũng kết thúc với toàn bộ dữ liệu đã hoàn hảo. Mục tiêu là **biết chính xác lỗi nào tồn tại, lỗi nào chặn go-live, lỗi nào xử lý được và bằng chứng cho kế hoạch chuyển đổi có khả thi hay không**.

Một cổng kiểm tra (*readiness gate*) có thể gồm:

| Nội dung | Tiêu chí đánh giá gợi ý |
|---|---|
| Phạm vi dữ liệu | Các đối tượng trong phạm vi ERP và dữ liệu lịch sử cần tra cứu có nguồn, chủ, trạng thái và phương án đích rõ ràng. |
| Chất lượng và vấn đề | Quy tắc bắt buộc được đo, các vấn đề chặn chuyển đổi đã xử lý hoặc có quyết định/phương án cụ thể trước cutover. |
| Quyền và trích xuất | Phương thức xuất được hỗ trợ, đã thử thành công và được phép sử dụng; có người vận hành và quy trình an toàn. |
| Đầy đủ, nhất quán | Khối lượng, khóa, quan hệ và các tổng kiểm soát khớp theo kỳ/snapshot; sai lệch có giải thích và biên bản. |
| Hiệu năng | Đã đo thời gian, tải và giới hạn; có kế hoạch xuất lại/delta phù hợp thời gian chuyển đổi. |
| Truy vết | Có nhật ký trích xuất, phiên bản quy tắc, file mẫu và bằng chứng đối soát được lưu bảo mật. |
| Chuyển giao trách nhiệm | Chủ dữ liệu, chủ hệ thống nguồn, nhóm di chuyển và chủ nghiệp vụ biết rõ việc còn mở, hạn chốt và người duyệt. |

Không tự dùng một ngưỡng 95% hoặc 99% cho mọi dữ liệu. Chẳng hạn, số điện thoại không bắt buộc có thể được chấp nhận thiếu theo chính sách; nhưng **mã lô bắt buộc để truy xuất nguồn gốc hoặc tổng số dư cần ghi sổ phải đạt ngưỡng chặt chẽ hơn**, thường yêu cầu khớp sau các điều chỉnh đã duyệt. Các ngưỡng và trường hợp ngoại lệ cần được ghi thành quyết định dự án.

## 14. Lỗi thường gặp khi khảo sát và cách tránh

| Cách làm sai | Tác hại | Cách phòng tránh |
|---|---|---|
| Chỉ xem báo cáo màn hình, chưa thử lấy dữ liệu thô. | Thiếu cột khóa, dòng chi tiết, dữ liệu đã hủy hoặc giới hạn xuất. | Chạy thử trích xuất theo tập dữ liệu và đối chiếu báo cáo nguồn. |
| Chỉ kiểm tra 100 dòng đầu tiên. | Bỏ qua trùng, null, ngoại lệ ít gặp, tải khối lượng lớn. | Profiling toàn bộ tập trong điều kiện cho phép, kèm mẫu phân tầng. |
| Tính tỷ lệ trùng mà không ghi định nghĩa. | Không so sánh được trước/sau, tranh cãi về số bản ghi lỗi. | Nêu khóa, cách chuẩn mã, mẫu số và cách tính dòng vượt mức. |
| Làm sạch trực tiếp trên production khi chưa được duyệt. | Mất chứng từ gốc hoặc thay đổi vận hành. | Sửa tại nguồn qua nghiệp vụ được ủy quyền, hoặc staging có đối chiếu/nhật ký. |
| Xuất một lần rồi giả định không có phát sinh mới. | Mất đơn hàng, công nợ hoặc giao dịch sau snapshot. | Chốt mốc thời gian, delta/CDC có kiểm chứng và diễn tập cutover. |
| Dùng file Excel với mã số dài và ngày mơ hồ. | Mất số 0 đầu, sai ngày hoặc làm tròn giá trị. | Xuất dạng giữ kiểu, quy định encoding, ngày, số và kiểm tra đọc lại. |
| Chỉ so tổng tiền hoặc tổng số lượng. | Chênh lệch chi tiết triệt tiêu nhau, sai khách hàng/kho/lô. | Đối soát theo khóa nghiệp vụ và từng chiều quan trọng. |
| Không kiểm tra quyền xuất và hợp đồng nhà cung cấp. | Đến gần go-live mới phát hiện không thể lấy đủ dữ liệu. | Kiểm tra sớm quyền, định dạng, chi phí, thời hạn và thử xuất. |
| Để số liệu nhạy cảm trong file mẫu, log và email. | Lộ thông tin khách hàng, tài chính hoặc dữ liệu cá nhân. | Phân loại, ẩn/giả danh, mã hóa và giới hạn quyền theo chính sách. |
| Không gán chủ xử lý cho lỗi dữ liệu. | Lỗi treo đến UAT hoặc go-live, không ai phê duyệt ngoại lệ. | Ghi sổ vấn đề, mức ảnh hưởng, hạn chốt, chủ xử lý và điều kiện đóng. |

## 15. Bài tập tình huống tự kiểm tra

Doanh nghiệp thương mại chuẩn bị chuyển danh mục nhà cung cấp và công nợ mở từ hệ thống kế toán cũ sang ERP. Bộ dữ liệu nhà cung cấp tại cùng snapshot có **5.000 dòng**, trong đó **100 dòng thiếu tên bắt buộc**, **tất cả có mã nhà cung cấp**, và có **4.940 mã phân biệt** sau khi chuẩn hóa mã theo quy tắc đã phê duyệt. File xuất thử công nợ mở có **1.990 dòng**, trong khi báo cáo chi tiết nguồn cùng snapshot có **2.000 dòng**. Tổng phải trả theo nguồn là **6.800 triệu VND**; file xuất ghi **6.792 triệu VND**. Nhà cung cấp hệ thống cũ chỉ cho phép xuất báo cáo CSV thủ công trong giờ làm việc; chưa rõ cách lấy các giao dịch thay đổi sau mỗi lần xuất.

Hãy thực hiện bốn yêu cầu:

1. Tính **tỷ lệ đầy đủ tên nhà cung cấp** và **số dòng mã trùng vượt mức**; giải thích vì sao không được tự cộng hai số lỗi để tính tổng số bản ghi cần sửa.
2. Xác định chênh lệch **số dòng** và **giá trị công nợ**; nêu ít nhất ba phép đối soát tiếp theo.
3. Đánh giá tính sẵn sàng của phương thức trích xuất và nêu những bằng chứng còn thiếu trước khi đưa vào kế hoạch cutover.
4. Đề xuất hai vấn đề quan trọng đưa vào sổ dữ liệu, nêu chủ sở hữu và điều kiện đóng.

### Gợi ý tự đối chiếu

| Chỉ tiêu | Cách tính | Kết quả |
|---|---|---|
| Đầy đủ tên nhà cung cấp | (5.000 − 100) / 5.000 × 100 | **98%** |
| Dòng mã trùng vượt mức | 5.000 − 4.940 | **60 dòng** |
| Chênh dòng công nợ | 2.000 − 1.990 | **10 dòng thiếu** |
| Chênh giá trị công nợ | 6.800 − 6.792 | **8 triệu VND thiếu** |

Không được cộng 100 và 60 thành 160 bản ghi lỗi duy nhất vì hai nhóm có thể giao nhau. Cần so công nợ theo **nhà cung cấp, số chứng từ, kỳ, loại tiền, trạng thái và tổng giá trị**; kiểm tra bộ lọc CSV, chứng từ điều chỉnh, các dòng mới phát sinh và việc phân trang/giới hạn xuất. **Phương thức xuất hiện chưa sẵn sàng** cho cutover nếu chưa xác minh được khả năng lấy toàn bộ, tốc độ, cách lấy delta và xử lý giờ xuất chỉ trong giờ làm việc.

Ví dụ hai vấn đề: `DQ-SUP-01` cho thiếu tên/trùng mã nhà cung cấp (chủ dữ liệu mua hàng phối hợp kế toán, đóng khi có quyết định xử lý và kiểm tra lại); `EXT-AP-01` cho thiếu 10 dòng và 8 triệu VND công nợ (quản trị nguồn phối hợp kế toán trưởng, đóng khi có trích xuất lại đầy đủ, đối soát chi tiết được ký và phương án lấy thay đổi sau snapshot đã được thử). Nếu không đạt điều kiện, phải giữ trạng thái chặn chuyển đổi hoặc trình phương án điều chỉnh phạm vi/lịch có thẩm quyền phê duyệt.

## 16. Checklist bàn giao khảo sát hiện trạng dữ liệu

- [ ] Đã thống nhất đối tượng cần chuyển, đối tượng chỉ lưu tra cứu và luồng dữ liệu tiếp tục tích hợp sau go-live chưa?
- [ ] Đã ghi hệ thống nguồn có thẩm quyền, chủ dữ liệu, khóa định danh, quan hệ và quy tắc lọc cho từng đối tượng chưa?
- [ ] Đã định nghĩa chiều chất lượng, quy tắc bắt buộc, tập dữ liệu, mẫu số và ngưỡng theo nghiệp vụ chưa?
- [ ] Đã đo được thiếu, trùng, sai miền giá trị, tham chiếu mồ côi, sai trạng thái và độ mới theo cùng snapshot chưa?
- [ ] Đã có sổ vấn đề với bằng chứng, chủ xử lý, mức ảnh hưởng, hạn chốt và quyết định ngoại lệ chưa?
- [ ] Đã xác minh quyền và phương thức xuất, lược đồ, giới hạn phân trang, tốc độ, định dạng và chi phí nhà cung cấp chưa?
- [ ] Đã thử xuất trên khối lượng đại diện, kiểm tra manifest/checksum, số dòng, khóa và tổng giá trị theo nghiệp vụ chưa?
- [ ] Đã có cách lấy delta, xử lý giao dịch đến muộn, xóa/hủy và chạy lại an toàn trước cutover chưa?
- [ ] Đã thống nhất phương án bảo mật dữ liệu, quyền truy cập, bảo quản và hủy tệp trích xuất thử chưa?
- [ ] Chủ nghiệp vụ, chủ hệ thống và nhóm dữ liệu đã ký nhận kết quả khảo sát, việc còn mở và điều kiện chuyển bước chưa?

**Kết quả cần đạt:** báo cáo chất lượng dữ liệu và khả năng trích xuất **có số đo, phạm vi, thời điểm, bằng chứng và người chịu trách nhiệm**; mọi sai lệch liên quan số dư, tồn kho, khóa và giao dịch mở phải được giải thích hoặc gắn điều kiện xử lý trước chuyển đổi. Đầu ra này là cơ sở để lập kế hoạch di chuyển và đối soát dữ liệu, chuẩn bị kiểm thử liên phòng ban và quyết định thời điểm go-live ERP có thể kiểm soát được.
