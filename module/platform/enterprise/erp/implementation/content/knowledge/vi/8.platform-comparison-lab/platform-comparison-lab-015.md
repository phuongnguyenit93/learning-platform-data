# Đánh dấu kết luận nào có chứng từ thử nghiệm và kết luận nào mới dựa trên tài liệu nhà cung cấp

## 1. Mục đích của lab đối chứng ERP

Khi lựa chọn giải pháp ERP, nhóm dự án thường nhận được nhiều loại phát biểu: nhà cung cấp giới thiệu một tính năng trong tài liệu, tư vấn viên trình diễn một màn hình, người dùng chạy thử một giao dịch, hoặc trưởng nhóm kết luận “giải pháp đáp ứng”. Những phát biểu này **không có cùng mức bằng chứng**.

Một bảng so sánh Odoo, ERPNext, SAP và Microsoft Dynamics có thể trông rất đầy đủ nhưng vẫn thiếu giá trị nếu không chỉ ra được: **kết luận nào được kiểm chứng bằng thao tác và chứng từ trong môi trường thử**, kết luận nào **chỉ được trích từ tài liệu nhà cung cấp**, và trường hợp nào **chưa có căn cứ để kết luận**.

Trong dịch vụ **ERP_IMPLEMENTATION**, lab đối chứng là cầu nối giữa **lựa chọn giải pháp**, **khảo sát fit–gap** và **triển khai**. Cùng một yêu cầu cần được truy vết từ dữ liệu đầu vào đến kết quả quan sát, quyết định chênh lệch, thiết kế cấu hình, tích hợp, phân quyền, di chuyển dữ liệu và ca SIT/UAT sau này. Bằng chứng của lab hỗ trợ ra quyết định lựa chọn; nó **không tự động thay cho nghiệm thu ERP đã triển khai**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân loại phát biểu thành **đã kiểm chứng bằng thử nghiệm**, **quan sát từ demo**, **mới dựa trên tài liệu**, **chỉ là lời khẳng định**, hoặc **chưa đánh giá**.
2. Thiết kế bộ hồ sơ bằng chứng gồm yêu cầu, dữ liệu, phiên bản, cấu hình, vai trò, thao tác, chứng từ, log và người xác nhận.
3. Chạy một phép so sánh có thể tái hiện với cùng dữ liệu TM-08, dừng ở **GR-81**, không gộp kết quả của những nhánh độc lập.
4. Ghi nhận riêng **độ đầy đủ của bằng chứng** và **mức độ đáp ứng nghiệp vụ**, tránh chấm một lời hứa như kết quả thử thành công.
5. Xây dựng bảng so sánh Odoo – ERPNext và quy trình mở rộng đối chứng sang SAP hoặc Dynamics bằng cùng mã và dữ liệu.
6. Chuyển các mục còn thiếu chứng cứ thành danh sách thử bổ sung, fit–gap, SIT/UAT và rủi ro triển khai.

## 2. Ba đối tượng khác nhau: yêu cầu, bằng chứng và kết luận

Để không nhầm lẫn, một dòng đánh giá phải tách:

| Thành phần | Câu hỏi cần trả lời | Ví dụ tại mốc GR-81 |
| --- | --- | --- |
| **Yêu cầu / tiêu chí** | Doanh nghiệp cần hệ thống làm đúng điều gì? | Theo chính sách lập hóa đơn dựa trên lượng hàng đã nhận, chỉ 60 chiếc đủ điều kiện từ PO-08 |
| **Kết quả kỳ vọng** | Khi chạy dữ liệu xác định, số/chứng từ/trạng thái phải là gì? | Nhận 60, còn 40, giá trị đủ điều kiện 6.000.000 đồng |
| **Bằng chứng** | Người đánh giá đã **trực tiếp nhìn thấy hoặc lưu được** điều gì, từ nguồn nào? | Phiếu GR-81, đơn PO-08, màn hình số còn mở, bản nháp hóa đơn, log hoặc báo cáo trong môi trường thử |
| **Kết quả thực tế** | Hệ thống đã cho ra số liệu/trạng thái nào? | Chỉ ghi đúng kết quả đọc được từ môi trường đang thử |
| **Kết luận** | Phạm vi nào đã chứng minh được, còn điều kiện gì? | “Đạt ca nhận hàng một phần ở cấu hình X” hoặc “chưa thử; tài liệu nói có thể cấu hình” |

**Một kịch bản được viết xong không phải một thử nghiệm đã chạy.** Một ảnh màn hình PO-08 có 100 chiếc cũng chưa chứng minh hệ thống chặn lập hóa đơn vượt lượng nhận. Bằng chứng phải gắn với **đúng tiêu chí** đang được đánh giá.

Phân biệt tiếp **chứng từ ERP** với **hồ sơ bằng chứng**:

- **Chứng từ ERP** là đối tượng nghiệp vụ phát sinh trong thử nghiệm, ví dụ PO-08, GR-81, IV-81.
- **Hồ sơ bằng chứng** là bản ghi chứng minh phép thử: ảnh hoặc bản xuất chứng từ, các thao tác, cấu hình, nhật ký, thời điểm, người chạy và nhận xét.
- Một chứng từ đơn lẻ có thể là **thành phần** của hồ sơ nhưng không chứng minh mọi yêu cầu khác.

## 3. Ngữ cảnh thực hành thuong-mai: chọn điểm đối chứng chung

Bài dùng **PRACTICE_CONTEXT id = thuong-mai**, tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**. Ca chính thuộc công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam, thời điểm chốt sổ **23:59 ngày 30/06/2026**. Dữ liệu tính bằng **VND**, thuế, chiết khấu và chênh lệch tỷ giá giả định bằng **0**; hàng **HH-08** tính theo **chiếc**. Tồn đầu, phải thu và phải trả của ca chính đều bằng 0.

Với **bài đối chứng nền này**, dừng ở **GR-81** trước khi đi tiếp sang các giao nhận, bán hàng, vận tải hoặc ngân hàng. Việc dừng đúng mốc cho phép hai nền tảng được so trên cùng trạng thái; những nhánh kiểm thử sau phải **khôi phục dữ liệu và chạy riêng**.

### 3.1. Dữ kiện cần giữ nguyên

| Trường | Giá trị từ TM-08 | Vai trò trong phép thử |
| --- | --- | --- |
| Pháp nhân/tổ chức | TM01; tổ chức mua M01 | Không để nhầm pháp nhân |
| Kho | K01 | Đối chiếu nhập và tồn theo kho |
| Nhà cung cấp | NCC-08 | Đối chiếu đối tác trên PO và hóa đơn |
| Mặt hàng / đơn vị tính | HH-08 / chiếc | Bảo đảm số lượng so sánh cùng đơn vị |
| Giá mua | **100.000 đồng/chiếc** | Tính giá trị đủ điều kiện |
| Yêu cầu mua | PR-08 duyệt **01/06/2026**, 100 chiếc | Truy vết nguồn PO |
| Đơn mua | PO-08 lập **02/06/2026**, **100 chiếc** | Tổng tiền **10.000.000 đồng** |
| Đợt nhập đầu | GR-81 ngày **04/06/2026**, **60 chiếc** | Lô **L8**, kiện **HU-81**, vị trí **A01** |
| Hóa đơn liên quan | IV-81, **6.000.000 đồng**, chưa thanh toán | Điểm đối chiếu hóa đơn theo hàng nhận |
| Phần PO còn mở sau GR-81 | **40 chiếc** | Không được biến thành nhận đủ |
| Hạn giao ban đầu | Đợt đầu **04/06**, đợt hai **06/06** | Đợt thứ hai nằm ngoài điểm dừng đối chứng này |

Phép tính phải tự kiểm tra được:

\[
\begin{aligned}
\text{Giá trị PO-08} &= 100\times100.000=10.000.000\ \text{đồng},\\
\text{Giá trị tương ứng GR-81} &= 60\times100.000=6.000.000\ \text{đồng},\\
\text{Số lượng PO còn mở} &=100-60=40\ \text{chiếc},\\
\text{Giá trị đơn chưa nhận} &=40\times100.000=4.000.000\ \text{đồng}.
\end{aligned}
\]

**Giả định chính sách trong bài:** lập hóa đơn mua theo **hàng đã nhận**. Kết quả “đủ điều kiện 6.000.000 đồng” là **tiêu chí kỳ vọng**, chưa phải xác nhận rằng một sản phẩm ERP bất kỳ đã thực hiện đúng. Cũng cần phân biệt giá trị đủ điều kiện với hóa đơn đã ghi sổ: tại thời điểm chỉ mới ghi nhận GR-81, phải kiểm tra bước sinh/ghi IV-81 trước khi khẳng định công nợ.

### 3.2. Những dữ kiện không được đưa vào lần chạy nền

Trong TM-08 còn có GR-82 ngày **07/06** nhận 40 chiếc, SO-08 bán 75 chiếc, RT-08 trả 5 chiếc, cước mua IN-08 ngày 15/06, thanh toán PAY-08 và các nhánh tín dụng, POS/WEB, giao dịch nội bộ, thuế, vốn lưu động. Đó là các ca có ý nghĩa cho phép thử tiếp theo, nhưng **không được cộng số liệu của chúng vào trạng thái dừng ở GR-81**.

Ví dụ, **giá vốn 7.700.000 đồng**, **tồn cuối kỳ 3.300.000 đồng** và **phải thu 3.200.000 đồng** là các số đối chứng **cuối ca chính sau nhiều sự kiện**, không dùng để kết luận ca nhập hàng đầu ngày 04/06. Tương tự, các nhánh tín dụng, hàng cuối cùng hoặc ngân hàng cần đặt lại dữ liệu; không dùng chúng làm “kết quả thực tế” cho điểm dừng PO-08/GR-81.

## 4. Hệ thống nhãn bằng chứng cần dùng nhất quán

Để dễ lọc và so sánh, mỗi kết luận phải có ít nhất **một nhãn nguồn bằng chứng** và một **trạng thái kiểm chứng**.

### 4.1. Nguồn bằng chứng

| Mã | Nguồn | Nội dung và giới hạn |
| --- | --- | --- |
| **LAB** | Nhóm doanh nghiệp trực tiếp chạy thử trong môi trường xác định | Có thể kiểm tra đầu vào, thao tác, chứng từ và đầu ra; chỉ chứng minh đúng phiên bản, cấu hình và kịch bản đã chạy |
| **DEMO** | Nhà cung cấp/tư vấn trình diễn | Có thể quan sát thao tác nhưng cần biết môi trường, dữ liệu và thiết lập; nếu khác ca TM-08, không được coi đã chạy ca TM-08 |
| **DOC** | Tài liệu kỹ thuật/chức năng có nguồn xác định của nhà cung cấp | Chứng minh tài liệu **mô tả** khả năng hoặc cách cấu hình; không chứng minh dữ liệu và thiết kế của doanh nghiệp đã chạy thành công |
| **CONTRACT** | SOW, đề xuất kỹ thuật hoặc cam kết hợp đồng | Xác nhận nghĩa vụ hoặc phạm vi được hứa, chưa thay thế bằng chứng thực thi |
| **CLAIM** | Lời trình bày, email, slide marketing, suy luận không kèm kiểm chứng | Cần kiểm tra tiếp; không gắn nhãn đã thử |
| **NONE** | Chưa có nguồn hoặc chưa xem xét | Không có cơ sở để kết luận |

Một kết luận có thể liên kết nhiều nguồn, chẳng hạn **DOC + LAB**. Khi đó phải nêu **bằng chứng LAB nào** chứng minh đúng kết quả, không chỉ cộng nhãn vào để tăng độ tin cậy.

### 4.2. Trạng thái kiểm chứng

| Mã trạng thái | Điều kiện gán | Cách viết kết luận được phép |
| --- | --- | --- |
| **LAB-PASS** | Đã chạy ca trong môi trường ghi nhận, đạt tiêu chí, có chứng từ/log và người xác nhận | “Đạt ca thử cụ thể theo phiên bản/cấu hình đã ghi” |
| **LAB-FAIL** | Đã chạy đúng tiền điều kiện, kết quả thực tế không đạt và có bằng chứng tái hiện | “Không đạt ca thử trong cấu hình đang xét”; tiếp tục phân tích nguyên nhân |
| **LAB-PARTIAL** | Chỉ một phần tiêu chí đã được chứng minh hoặc có lỗi chưa xác định nguyên nhân | “Đạt phần X, chưa xác nhận phần Y” |
| **DEMO-ONLY** | Chỉ quan sát demo, chưa chạy độc lập bằng dữ liệu/điều kiện yêu cầu | “Đã được trình diễn trong môi trường nhà cung cấp; cần lab xác nhận” |
| **DOC-ONLY** | Có tài liệu hợp lệ nhưng chưa chạy đúng ca | “Tài liệu mô tả khả năng; hiệu quả với TM-08 chưa được thử” |
| **CLAIM-ONLY** | Chỉ có tuyên bố, đề xuất hoặc suy luận | “Chưa có bằng chứng đủ để đánh giá” |
| **NOT-TESTED** | Chưa chạy và chưa có nguồn khả dụng | “Chưa kiểm chứng”; không ghi pass/fail |

**LAB-FAIL không tự động có nghĩa sản phẩm vĩnh viễn không hỗ trợ.** Có thể do cấu hình, phân quyền, phiên bản, bản địa hóa hoặc lỗi trong script. Bằng chứng fail chỉ cho phép kết luận **ca này chưa đạt ở điều kiện đã chạy**, cho đến khi điều tra và thử lại. Ngược lại, DOC-ONLY cũng không thể chuyển thành LAB-PASS chỉ vì tài liệu có ảnh giao diện tương tự.

### 4.3. Hai trục không nên gộp thành một

Nên lưu **trạng thái nguồn bằng chứng** và **mức độ fit–gap** ở hai cột riêng. Ví dụ:

- **LAB-PASS + Fit bằng cấu hình:** đã chạy thành công, cần quy tắc cấu hình đã nêu.
- **LAB-PASS + Fit chuẩn:** đã chạy thành công bằng cách sử dụng chức năng chuẩn của phiên bản ghi nhận.
- **DOC-ONLY + Fit được nhà cung cấp đề xuất:** mới là giả thuyết, chờ kiểm chứng.
- **LAB-FAIL + Chưa xác định nguyên nhân:** cần phân tích trước khi ghi “Gap sản phẩm”.

Nếu chưa có LAB hoặc bằng chứng tương đương đủ mạnh, cột “Fit–gap cuối cùng” nên là **tạm đánh giá/đang mở**, tránh dùng nhãn khẳng định.

## 5. Định nghĩa một “chứng từ thử nghiệm” đủ để kiểm toán lại

Mỗi hồ sơ lab nên có khả năng trả lời: **ai chạy, chạy gì, trên hệ thống nào, lúc nào, với dữ liệu nào và kết quả đã được ghi nhận ra sao?**

| Trường | Nội dung cần thu thập | Ví dụ hoặc quy tắc |
| --- | --- | --- |
| **Evidence ID** | ID duy nhất của bằng chứng | EVD-TM08-GR81-OD-001 hoặc mã tương đương |
| **Requirement ID** | Tiêu chí cần chứng minh | REQ-PO-RECEIPT-01 |
| **Test ID / version** | Script và bản dữ liệu | TEST-TM08-01 / data TM-08-v1 |
| **Sản phẩm** | Tên, phiên bản, edition, module/bản địa hóa | Ghi đúng thông tin môi trường, không tự đoán |
| **Môi trường** | Sandbox, demo instance, cấu hình liên quan | ID môi trường; xác nhận không phải production |
| **Người thực hiện** | Họ tên hoặc vai trò, bên tổ chức | Người chạy và người quan sát/chấp thuận |
| **Thời điểm** | Giờ bắt đầu/kết thúc, múi giờ | Dùng giờ Việt Nam; ghi cả ngày hệ thống nếu khác |
| **Tiền điều kiện** | Snapshot/reset, quyền, dữ liệu master, chính sách | TM01/K01/NCC-08/HH-08; lập hóa đơn theo nhận |
| **Thao tác** | Các bước và tài khoản đã dùng | Tạo PO-08, nhận GR-81, thử sinh IV-81 |
| **Kết quả kỳ vọng** | Trạng thái/số cụ thể | 60 đã nhận, 40 còn mở, 6.000.000 đủ điều kiện |
| **Kết quả thực tế** | Con số/mã giao dịch thực sự xuất hiện | Không được chép nguyên kỳ vọng nếu chưa xem |
| **Tệp chứng cứ** | Ảnh, xuất CSV/PDF, log, video có phép, báo cáo | Có đường dẫn, thời điểm và liên kết ID test |
| **Sai lệch/phân tích** | Điều gì khác mong muốn, nguyên nhân xác minh được hay chưa | Cập nhật issue và lần chạy lại |
| **Người xác nhận** | Chủ quy trình, kế toán, IT tùy tiêu chí | Chữ ký hoặc bình luận có dấu thời gian |

Nên dùng thư mục/quản lý bằng chứng có quyền truy cập phù hợp, tên tệp có quy tắc, lịch sử phiên bản và **mã hash/checksum** nếu cần chứng minh bản xuất không bị thay đổi. Không chỉnh sửa nội dung chứng từ gốc để làm cho phép thử đạt. Nếu cần che dữ liệu nhạy cảm trong ảnh, lưu bản được phép sử dụng và quy trình đối chiếu với bản gốc theo chính sách.

**Ảnh chụp màn hình có giới hạn:** ảnh đơn mua chứng minh đơn đã tồn tại và số lượng được hiển thị lúc chụp; không nhất thiết chứng minh hậu quả trên sổ cái, cấm ghi hóa đơn vượt lượng, lưu dấu vết sửa đổi hay idempotency. Muốn kết luận những phần đó phải có bằng chứng tương ứng.

## 6. Tài liệu nhà cung cấp: khi nào đủ để ghi DOC-ONLY?

Khi đọc tài liệu, người đánh giá cần lưu **định danh nguồn** thay vì chỉ ghi “theo website”. Một trích dẫn kỹ thuật có ích nên kèm:

1. **Tên sản phẩm và phiên bản/edition** mà tài liệu áp dụng.
2. **Đường dẫn và tên tài liệu/trang/mục**, ngày truy cập và ngày hoặc phiên bản xuất bản nếu có.
3. **Điều kiện áp dụng:** module phải cài, tính năng phải bật, cấu hình cần có, vai trò, giới hạn phiên bản hoặc bản địa hóa.
4. **Nội dung gốc liên quan đến đúng yêu cầu**, diễn giải ngắn điều tài liệu thực sự cam kết; phân biệt tính năng chuẩn với ví dụ tùy biến.
5. **Khoảng trống còn lại:** dữ liệu TM-08, quy tắc theo hàng nhận và kiểm soát hóa đơn đã được chứng minh trong môi trường doanh nghiệp hay chưa.

Tài liệu kiến trúc/API có giá trị cho xác định phương án kỹ thuật; tài liệu hướng dẫn cấu hình có giá trị để dựng lab; bảng tính năng bán hàng có thể giúp lọc ban đầu. **Không tài liệu nào tự là bằng chứng về một lần chạy TM-08** nếu không gắn kết quả giao dịch quan sát được.

Không suy rằng tài liệu dành cho một bản sản phẩm sẽ áp dụng nguyên cho bản khác. Khi so sánh **Odoo, ERPNext, SAP hoặc Dynamics**, luôn cần ghi rõ **sản phẩm cụ thể, phiên bản, edition/gói, module và cấu hình**. Tên họ sản phẩm như “SAP” hoặc “Dynamics” chưa đủ để kết luận một quy trình đã hỗ trợ.

### 6.1. Cách ghi kết luận từ tài liệu

**Cách ghi sai:** “Odoo/ERPNext/SAP/Dynamics đều đạt yêu cầu lập hóa đơn theo lượng hàng nhận.”

**Cách ghi đúng khi mới có tài liệu:** “Tài liệu của sản phẩm X, phiên bản Y, mục Z mô tả cách cấu hình lập hóa đơn có tham chiếu lượng đã nhận. Chưa thực hiện TEST-TM08-01 trên phiên bản/cấu hình đó; trạng thái **DOC-ONLY**, cần xác minh số 60/40/6.000.000 và kiểm soát vượt nhận.”

Nếu **chưa hề mở hoặc nhận được tài liệu**, phải ghi **NOT-TESTED/NONE** hoặc **CLAIM-ONLY** tùy có lời khẳng định hay không; không tự gắn DOC-ONLY khi không có tài liệu nguồn.

## 7. Chuẩn hóa phép đối chứng giữa các nền tảng

Cách bấm nút có thể khác, nhưng **đầu vào, quy tắc và đầu ra cần chứng minh phải giống nhau**. Không đòi mọi giao diện sử dụng cùng một tên màn hình; đòi chứng từ và số liệu tương đương.

### 7.1. Bộ cấu hình bắt buộc ghi trước khi chạy

| Hạng mục | Điều kiện dùng chung | Dữ liệu cần ghi riêng theo sản phẩm |
| --- | --- | --- |
| Công ty/kho | TM01, K01 | Cách tạo pháp nhân, chi nhánh, kho và quyền người dùng |
| Đối tác | NCC-08, cùng quy tắc mua hợp lệ tại mốc 04/06 | Cách đặt mã nhà cung cấp và ánh xạ mã |
| Hàng hóa | HH-08, đơn vị chiếc, giá mua 100.000 VND | Nhóm hàng, định giá và cấu hình liên quan |
| Nguồn nhu cầu | PR-08 duyệt 01/06, 100 chiếc | Cách chuyển PR thành PO hoặc cơ chế tương đương |
| Đơn mua | PO-08 ngày 02/06, 100 chiếc | ID nội bộ có thể khác, nhưng tham chiếu nghiệp vụ PO-08 phải giữ |
| Nhập hàng | GR-81 ngày 04/06, 60 chiếc, L8/HU-81/A01 | Cách biểu diễn lô, kiện và vị trí; tính năng thiếu phải ghi gap |
| Chính sách hóa đơn | Chỉ lượng **đã nhận** mới đủ điều kiện theo giả định bài | Tên tham số, vị trí cấu hình, hình thức kiểm soát |
| Tiền tệ/thuế | VND; ca chính thuế 0 | Cách đặt thuế mẫu và làm tròn |
| Vai trò | Người mua, thủ kho, kế toán phải trả, người phê duyệt phù hợp | Tên tài khoản thử, nhóm quyền, cấu hình SoD |
| Điểm dừng | Ngay sau GR-81, trước GR-82 và các luồng khác | Snapshot ID, thời điểm, phiên bản dữ liệu |

Nếu hệ thống dùng ID tự sinh, lưu **bảng ánh xạ** PO-08 → số PO thực tế, GR-81 → số phiếu nhập thực tế. Không tự ý đổi dữ liệu định lượng hoặc đổi bước nghiệp vụ để sản phẩm dễ đạt hơn. Nếu một chức năng đòi thêm cấu hình, ghi rõ việc đó và thời lượng, không giấu trong khâu chuẩn bị.

### 7.2. Quy trình tái lập môi trường

1. Chọn sandbox được phê duyệt; kiểm tra phiên bản/edition và module.
2. Tạo/cập nhật tổ chức TM01, kho K01, đối tác NCC-08, hàng HH-08 theo bản dữ liệu.
3. Xác nhận tiền điều kiện: tồn đầu, AR/AP đầu bằng 0 trong phạm vi bài; không có GR/IV cũ của lần thử trước.
4. Đặt chính sách **lập hóa đơn theo hàng đã nhận** và chụp bản cấu hình.
5. Lưu snapshot hoặc quy trình reset đủ để tạo lại trạng thái giống nhau.
6. Chạy đúng test case và lưu từng chứng từ quan sát được.
7. Đặt lại môi trường trước thử đối tác/phiên bản khác hoặc các nhánh ngoại lệ.

Nếu không tạo được cùng tiền điều kiện, ghi **chưa so sánh được** và lý do; không lấy kết quả của hai môi trường khác trạng thái làm xếp hạng chính thức.

## 8. Kịch bản bắt buộc TEST-TM08-01: dừng tại GR-81

**Mục tiêu:** kiểm chứng số còn mở trên đơn mua, số nhận thực tế và điều kiện lập hóa đơn theo lượng nhận, với khả năng truy vết chứng từ ở môi trường thử.

| Bước | Thao tác | Kết quả phải quan sát | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| 0 | Reset về trạng thái trước PO; kiểm tra các dữ liệu mẫu | Không có chứng từ trùng từ lần thử trước; đúng TM01/K01/NCC-08/HH-08 | Ảnh cấu hình/snapshot, mã môi trường |
| 1 | Xác minh PR-08 đã duyệt **01/06** cho 100 chiếc | Có tham chiếu nhu cầu được duyệt | PR hoặc tham chiếu tương đương, dấu vết phê duyệt |
| 2 | Lập/duyệt PO-08 ngày **02/06**, 100 chiếc × 100.000 | Tổng **10.000.000 đồng**, số lượng đặt 100 | PO, bảng chi tiết dòng, mã đối tác |
| 3 | Ghi nhận GR-81 ngày **04/06** với **60 chiếc** | Ghi nhận đúng 60 chiếc của HH-08 ở K01; tham chiếu lô L8/HU-81/A01 nếu cấu hình hỗ trợ | Phiếu nhận/nhập, dòng số lượng, liên kết PO |
| 4 | Mở lại PO-08, xem trạng thái thực hiện | **Đã nhận 60; còn mở/chưa nhận 40**, không bị coi là nhận đủ 100 | Ảnh hoặc xuất báo cáo PO sau GR |
| 5 | Kiểm tra nghiệp vụ lập hóa đơn theo lượng nhận | Giá trị hóa đơn **đủ điều kiện** tối đa là **6.000.000 đồng** đối với lượng đã nhận, trước thuế | Giao diện tạo hóa đơn, lượng/giá trị được phép, tham số cấu hình |
| 6 | Nếu phạm vi test gồm ghi IV-81, thực hiện hợp lệ | **IV-81 = 6.000.000 đồng**, chưa thanh toán; vẫn còn 40 chiếc chưa nhận | Hóa đơn đã ghi và sổ AP nếu được yêu cầu |
| 7 | Xuất dấu vết test và chốt lần chạy | Dữ liệu, trạng thái, giờ, phiên bản được lưu, không trộn với GR-82 | Evidence ID, test log, người xác nhận |

**Điểm dừng chuẩn:** phải ghi kết luận tối thiểu ngay tại **GR-81**. Bước IV-81 có thể là bước kiểm tra bổ sung đi liền chính sách lập hóa đơn: nếu chỉ quan sát được “đủ điều kiện tạo hóa đơn”, kết luận phải giới hạn ở **khả năng đề xuất hóa đơn**, chưa được khẳng định bút toán AP hoặc kiểm soát trùng đã chạy.

### 8.1. Tiêu chí đạt và điều kiện chưa đủ bằng chứng

Một ca **LAB-PASS cho yêu cầu nhận một phần và giá trị đủ điều kiện** cần có:

- PO/GR có **mã tham chiếu rõ**, đúng 100 đặt, 60 nhận, 40 còn mở.
- Bằng chứng **cấu hình chính sách theo hàng nhận** đã bật và áp dụng cho giao dịch.
- Màn hình hoặc bản xuất cho thấy **6.000.000 đồng** đủ điều kiện, có thể truy ngược từ 60 × 100.000.
- Không có chứng từ cũ hoặc GR-82 làm thay đổi số nhận trong lần thử.
- Người kiểm nghiệp vụ ký nhận kết quả, người kiểm kỹ thuật xác nhận môi trường và cấu hình.

Nếu chỉ có ảnh báo “Đã nhận 60” nhưng chưa kiểm tra điều kiện hóa đơn, gán **LAB-PARTIAL**, không gán LAB-PASS cho cả ba yêu cầu. Nếu nhà cung cấp chỉ dẫn đến một trang mô tả “hỗ trợ nhập một phần”, gán **DOC-ONLY**, không điền số 60/40 như số đã quan sát.

### 8.2. Nhánh kiểm soát độc lập: IV-81 vượt lượng nhận

TM-08 có một bài thử riêng: đối với **IV-81**, dung sai số lượng bằng **0** và đơn giá vẫn **100.000 đồng/chiếc**. Hãy **đặt lại dữ liệu** về trạng thái sau GR-81, rồi:

1. Nhập **bản nháp hóa đơn 61 chiếc** (giá trị **6.100.000 đồng**) khi mới nhận 60.
2. Kiểm tra hệ thống **giữ bản nháp/chặn ghi sổ** vì vượt 1 chiếc, tương ứng **100.000 đồng**.
3. Sửa về **60 chiếc / 6.000.000 đồng** và xác minh được ghi hợp lệ theo chính sách.
4. Gửi lại cùng **nhà cung cấp, số hóa đơn và giá trị** để thử cơ chế chặn trùng.

Ca này có thể ghi **TEST-TM08-02**, tuyệt đối không dùng kết quả của nó để tự động đánh dấu TEST-TM08-01 là đã chạy hoặc ngược lại. Cần lưu cả dấu vết **bị chặn** và **hợp lệ**, người dùng thực hiện và lịch sử thao tác.

## 9. Bảng so sánh Odoo, ERPNext, SAP và Dynamics cần điền thế nào?

### 9.1. Bảng mở đầu trước khi thử: không giả định đã có kết quả

Trong nội dung giao việc này **chưa có dữ liệu chạy lab thực tế, tệp chứng từ hay đường dẫn tài liệu nhà cung cấp**. Vì vậy bảng ban đầu phải trung thực như sau; đây là **trạng thái hồ sơ học tập tại thời điểm chuẩn bị**, không phải nhận định về chất lượng sản phẩm.

| Nền tảng cần đánh giá | Bộ kiểm thử chuẩn | Trạng thái khởi tạo | Bằng chứng đã được cung cấp | Việc cần làm |
| --- | --- | --- | --- | --- |
| **Odoo** | TEST-TM08-01 với PO-08, GR-81 | **NOT-TESTED** | Chưa có chứng từ lab/dẫn chiếu tài liệu trong đề | Ghi phiên bản, cấu hình, chạy và lưu chứng từ |
| **ERPNext** | Cùng TEST-TM08-01 và dữ liệu | **NOT-TESTED** | Chưa có chứng từ lab/dẫn chiếu tài liệu trong đề | Chạy cùng mốc và mức cấu hình, lưu chứng từ |
| **SAP** (xác định đúng sản phẩm) | Dùng lại PO-08, HH-08, GR-81 | **NOT-TESTED** | Chưa có chứng từ lab/dẫn chiếu tài liệu trong đề | Xác định sản phẩm/phiên bản/edition và cách ánh xạ quy trình, rồi đối chứng |
| **Dynamics** (xác định đúng sản phẩm) | Dùng lại PO-08, HH-08, GR-81 | **NOT-TESTED** | Chưa có chứng từ lab/dẫn chiếu tài liệu trong đề | Xác định sản phẩm/phiên bản/module và đối chứng cùng kịch bản |

Những chữ **NOT-TESTED** trên là đánh dấu của **bảng minh họa chưa nhận đầu ra**, không ngụ ý ngoài thực tế không ai từng thử các nền tảng này. Khi có chứng cứ, đổi trạng thái từng **yêu cầu/kịch bản/phiên bản**, không đổi hàng loạt cả sản phẩm thành “PASS”.

### 9.2. Cấu trúc bảng kết quả sau khi chạy

| ID yêu cầu | Hệ thống/phiên bản | Đầu ra kỳ vọng TM-08 | Thực tế đã quan sát | Nguồn + ID bằng chứng | Trạng thái | Fit–gap / giới hạn |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-01 | Odoo / điền phiên bản | PO 100, giá trị 10.000.000 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |
| REQ-02 | Odoo / điền phiên bản | Sau GR-81 nhận 60, còn 40 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |
| REQ-03 | Odoo / điền phiên bản | Đủ điều kiện hóa đơn 6.000.000 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |
| REQ-01 | ERPNext / điền phiên bản | PO 100, giá trị 10.000.000 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |
| REQ-02 | ERPNext / điền phiên bản | Sau GR-81 nhận 60, còn 40 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |
| REQ-03 | ERPNext / điền phiên bản | Đủ điều kiện hóa đơn 6.000.000 | **Chưa điền** | **Chưa có** | NOT-TESTED | Chưa đánh giá |

Khi mở rộng sang SAP và Dynamics, **nhân bản các ID REQ-01/02/03** và đổi riêng môi trường, mã chứng từ ánh xạ, bằng chứng, kết quả. Đừng tạo tiêu chí dễ hơn cho nền tảng thứ ba hoặc tự lược bỏ ngoại lệ vì sản phẩm trình diễn quy trình khác.

### 9.3. Ví dụ cách cập nhật khi một lần chạy đã được xác nhận

**Ví dụ giả định về phương pháp ghi hồ sơ, không phải kết quả Odoo/ERPNext đã xảy ra:**

| Nhận định | Có gì trong hồ sơ? | Đánh dấu đúng |
| --- | --- | --- |
| “Hệ thống X ghi nhận GR-81 = 60, PO còn 40” | Nhóm tự chạy và lưu PO/GR sau nhận, cùng phiên bản, cấu hình và người ký | **LAB-PASS** cho REQ-02 |
| “Hệ thống X cho phép hóa đơn theo lượng nhận” | Có trang tài liệu nhà cung cấp nhưng chưa thao tác IV-81 | **DOC-ONLY** cho REQ-03 |
| “Hệ thống Y ghi nhận nhập một phần” | Tư vấn viên trình diễn giao dịch khác, không phải HH-08/GR-81 | **DEMO-ONLY** cho phạm vi đã trình diễn; TEST-TM08-01 vẫn chưa chạy |
| “Hệ thống Z chắc chắn chống được mọi hóa đơn trùng” | Chỉ có câu trả lời qua email, không có test hoặc tài liệu chi tiết | **CLAIM-ONLY**; mở phép thử TEST-TM08-02 |
| “Hệ thống X đạt mọi kiểm soát mua hàng” | Chỉ có bằng chứng PO và GR, không có kiểm tra hóa đơn, phân quyền, thanh toán | **Không được phép kết luận tổng quát** |

Không dùng giả định trong bảng này để thay cho việc chạy thực tế. Khi đã chạy, **điền số thật quan sát**; nếu là 59/41 hoặc công nợ sai, phải ghi đúng số đó và mở issue.

## 10. Kiểm tra quan hệ giữa nguồn tài liệu và bằng chứng trong thực nghiệm

Một kết luận mạnh cần **dây truy vết** từ yêu cầu đến bằng chứng:

~~~mermaid
flowchart LR
    A["Yêu cầu: theo hàng đã nhận"] --> B["Kịch bản TEST-TM08-01"]
    B --> C["Dữ liệu PO-08 / GR-81"]
    C --> D{"Đã chạy trong môi trường xác định?"}
    D -- "Có" --> E["Chứng từ, log và số thực tế"]
    E --> F["Đối chiếu 60 / 40 / 6.000.000"]
    F --> G["LAB-PASS, LAB-FAIL hoặc LAB-PARTIAL"]
    D -- "Chưa" --> H["Tài liệu hoặc demo nhà cung cấp"]
    H --> I["DOC-ONLY / DEMO-ONLY / CLAIM-ONLY"]
    G --> J["Fit–gap và việc phải kiểm chứng tiếp"]
    I --> J
~~~

**Mỗi mũi tên phải có dữ liệu hoặc đường dẫn thật.** Ví dụ, chỉ gắn một ảnh PO không có số nhận với REQ-02 là đứt truy vết tại bước GR-81. Nếu trang tài liệu không cho biết phiên bản, liên kết kết luận tới DOC cần có cờ **“điều kiện áp dụng chưa xác minh”**.

## 11. Nhận diện bằng chứng yếu và kết luận quá phạm vi

| Tình huống thường gặp | Vấn đề | Cách sửa |
| --- | --- | --- |
| Tài liệu hãng nói “hỗ trợ partial receipt”, báo cáo ghi “đã thử đạt” | Nhầm **DOC** thành **LAB** | Ghi DOC-ONLY, mở ca TEST-TM08-01 |
| Ảnh phiếu nhận 60, không có PO hoặc số còn mở | Chưa chứng minh điều kiện PO còn 40 | Bổ sung trạng thái PO sau GR, liên kết chứng từ |
| Demo nhà cung cấp dùng 50 món hàng khác, đánh dấu đạt TM-08 | Không cùng dữ liệu/tiền điều kiện | Ghi DEMO-ONLY, yêu cầu chạy đúng HH-08/PO-08 |
| Hệ thống có màn hình nhập 61 chiếc nhưng người thử không bấm ghi sổ | Chưa thấy cơ chế chặn vượt dung sai | Thử lưu/ghi hợp lệ và chụp thông báo, trạng thái bút toán |
| Nhà cung cấp đã cấu hình thêm quy tắc nhưng bảng ghi “tính năng chuẩn mặc định” | Che giấu nỗ lực triển khai | Ghi phiên bản cấu hình, Fit bằng cấu hình, rủi ro nâng cấp |
| Thử bằng quyền quản trị viên rồi khẳng định đã đạt phân quyền | Tài khoản thử có thể vượt kiểm soát | Chạy lại đúng vai trò, thử thao tác trái quyền |
| Một màn hình hiển thị “Posted”, không kiểm tra sổ AP | Chưa xác nhận tác động kế toán | Bổ sung bút toán và đối chiếu với hóa đơn |
| Kịch bản lỗi do dữ liệu chuẩn bị sai, kết luận sản phẩm không hỗ trợ | Lẫn lỗi setup với gap sản phẩm | Ghi LAB-FAIL kèm nguyên nhân đang điều tra, reset rồi chạy lại |
| Chỉ có bản ghi tự đánh giá của người chạy | Thiếu xác nhận nghiệp vụ độc lập | Bổ sung chữ ký chủ quy trình/kiểm soát phù hợp |
| Dùng tài liệu một phiên bản cho kết quả chạy phiên bản khác | Không biết hành vi thực tế giống nhau không | Gắn riêng phiên bản, kiểm thử hồi quy nếu thay đổi |

### 11.1. Khi nào có thể kết luận “không đáp ứng”?

Cần phân biệt **test không đạt** với **gap không thể đáp ứng**. Nếu đã chạy đúng tiền điều kiện và hệ thống không chặn hóa đơn 61 chiếc, bước đầu kết luận **LAB-FAIL tại cấu hình và phiên bản được thử**. Trước khi kết luận giải pháp không thể đáp ứng, phải kiểm tra:

1. Có cấu hình hỗ trợ quy tắc đang tắt hoặc chưa cấp quyền đúng không?
2. Tài liệu có chỉ rõ phần này thuộc module/edition khác không?
3. Yêu cầu của doanh nghiệp có được mô tả đủ rõ và hợp lệ không?
4. Nhà cung cấp có đề xuất giải pháp **cấu hình, tùy biến, tích hợp hoặc workaround** với chi phí/rủi ro gì?
5. Có cần PoC độc lập để xác nhận giới hạn thay vì dựa vào một lần lỗi?

Sau điều tra, vẫn phải lưu bằng chứng fail ban đầu và mã lần chạy lại. Không sửa mất lịch sử vì lần sau đạt.

## 12. Cần xử lý việc “đã thử” ở đúng mức độ chi tiết

Kết luận thường có **ba độ hạt**:

- **Bước:** “Tạo được GR-81 và ghi 60 chiếc”.
- **Kịch bản:** “PO-08 nhận một phần, còn 40 và chỉ lập hóa đơn cho 60 theo chính sách”.
- **Quy trình:** “Mua hàng đến thanh toán đáp ứng đầy đủ, gồm phân quyền, kiểm soát nhà cung cấp, kho, hóa đơn, thanh toán, đối soát và khóa sổ”.

Một bước **không tự chứng minh cả kịch bản**; một kịch bản **không tự chứng minh cả quy trình**. Trong TM-08, dừng tại GR-81 chưa kiểm tra:

- **HOLD-08:** đình chỉ mua mới ngày 05/06 nhưng vẫn cho phép tiếp nhận phần cũ theo quyết định đúng thẩm quyền, đồng thời khóa thanh toán độc lập.
- **IV-81:** nhập sai 61 chiếc phải giữ bản nháp, và hóa đơn trùng theo nhà cung cấp/số hóa đơn/giá trị phải bị chặn.
- **DL-82 và RT-08:** xử lý scanner gửi lại, nhận trễ và trả hàng không nhân đôi số lượng.
- **PAY-08:** ACK, mất phản hồi, dòng bị trả, sao kê và gửi lại không gây thanh toán trùng.

Từng phần cần **test ID, dữ liệu khởi tạo và bằng chứng riêng** trước khi kết luận end-to-end. Không trộn nhánh thử HOLD với nhánh “chỉ chặn IV-81”, không gộp nhánh tín dụng với SO-08, không cộng thêm kết quả thuế giả lập 10% vào ca chính thuế bằng 0.

## 13. Lập kế hoạch thử tiếp theo dựa trên lỗ hổng bằng chứng

Sau mốc GR-81, đánh dấu “chưa có bằng chứng” cho các rủi ro chưa kiểm, rồi ưu tiên theo ảnh hưởng:

| Test kế tiếp | Dữ liệu TM-08 liên quan | Rủi ro cần chứng minh | Chứng cứ trọng tâm |
| --- | --- | --- | --- |
| **TEST-TM08-02: Hóa đơn sai/trùng** | IV-81 đúng 60 chiếc; nháp 61 chiếc, dung sai 0 | Thanh toán vượt lượng nhận hoặc trùng hóa đơn | Trạng thái bản nháp 61, chặn ghi, IV đúng, lịch sử trùng |
| **TEST-TM08-03: Đình chỉ NCC** | HOLD-08 ngày 05/06, 40 chiếc PO còn mở; NCC-88 cùng DK08, khác TK | Mở quyền trái phép, nhầm khóa mua mới và thanh toán | Log quyền, đơn mới bị chặn, duyệt tiếp nhận đơn cũ, kiểm tra tài khoản qua đầu mối đã đăng ký |
| **TEST-TM08-04: Kho và trả hàng** | DL-82 lấy 25, RT-08 trả 5, mã retry giữ nguyên | Trừ tồn hoặc hoàn tồn hai lần | Phiếu xuất/nhập, kiện HU-RT08, log idempotency |
| **TEST-TM08-05: Ngân hàng giả lập** | PAY-08, P1/P2, ACK-08, BK-81/BK-82 | Mất ACK, trả dòng, trả tiền trùng | Mã lệnh gốc, hai dòng sao kê duy nhất, log phê duyệt/đối soát |
| **TEST-TM08-06: Khóa sổ chính** | 30/06/2026, đối chiếu tồn/AR/AP và cước | Ghi sai giá vốn và công nợ | Sổ chi tiết, bút toán phân bổ cước, đối chiếu các số kiểm soát |

Các phép thử **có thể ưu tiên**, không phải bằng chứng đã chạy. Test kế tiếp phải dùng đúng mốc, mã, đơn vị và điều kiện của nhánh liên quan. **Đặt lại dữ liệu khi bài yêu cầu**, đặc biệt đối với tình huống độc lập về tín dụng, chiếc hàng cuối, thuế, giao dịch liên công ty và vốn lưu động.

### 13.1. Minh họa mở rộng thử nghiệm theo rủi ro tích hợp

TM-08 ghi **DL-82** xuất thực **11/06** nhưng ERP nhận phiếu xuất **12/06**, sau đó có **RT-08** vào ngày 12/06. Khi thử phần này, phải phân biệt **ngày xuất thực** với **ngày thông điệp về ERP**, gắn khóa DL-82 và không tạo thêm chuyến. Chỉ khi đã chạy đúng thử nghiệm, lưu được log, phiếu xuất và kết quả chống trùng, mới chuyển kết luận từ DOC-ONLY/NOT-TESTED sang trạng thái LAB phù hợp.

Đối với phép thử ngân hàng, dùng **tệp giả lập trong môi trường thử**, không đưa tài khoản thật. Việc một giao diện có mô tả API “hỗ trợ phản hồi trạng thái” trong tài liệu chưa chứng minh xử lý đúng tình huống **P1 mất phản hồi, P2 bị trả và BK-82 gửi lại**; cần chạy riêng với đối chiếu hai dòng sao kê duy nhất.

## 14. Đánh giá và chấm điểm mà không thưởng cho thiếu chứng cứ

Chấm điểm nên dựa trên hai chỉ tiêu tách biệt:

1. **Độ phủ bằng chứng:** bao nhiêu tiêu chí cần đánh giá có chứng cứ trực tiếp, phù hợp và đủ điều kiện.
2. **Mức độ đáp ứng:** trong số tiêu chí **đã được kiểm chứng**, có bao nhiêu đạt, đạt một phần hoặc không đạt.

Không nên gộp “chưa thử” với “thử không đạt”: một bên chưa có môi trường lab khác với bên đã chạy và phát hiện lỗi. Đồng thời, không nên coi “chưa thử” như điểm đạt để một nhà cung cấp nhiều lời hứa đứng đầu.

### 14.1. Công thức theo dõi

Ví dụ giả định hội đồng chọn **5 tiêu chí cần kiểm chứng** trong một vòng, trong đó **2 tiêu chí đã đủ chứng cứ LAB**, **1 tiêu chí có tài liệu nhưng chưa chạy**, **2 tiêu chí chưa có nguồn**:

\[
\text{Độ phủ kiểm chứng trực tiếp}=\frac{2}{5}\times100\%=40\%.
\]

Giả sử trong 2 tiêu chí đã thử, **1 đạt và 1 không đạt**, tỷ lệ đạt **trên tiêu chí đã thử** là:

\[
\text{Tỷ lệ đạt trong phần đã thử}=\frac{1}{2}\times100\%=50\%.
\]

Hai tỷ lệ có **mẫu số khác nhau**. Tuyệt đối không ghi “giải pháp đáp ứng 50% tổng yêu cầu” khi mới thử được 40% số tiêu chí. Báo cáo phải có cả kết quả đã thử, phần chưa thử và rủi ro thiếu bằng chứng.

Nếu dùng điểm trọng số, cần quy định trước cách xử lý DOC-ONLY, DEMO-ONLY và NOT-TESTED. Một lựa chọn thận trọng là **không chấm điểm kết quả cuối cùng** cho tiêu chí bắt buộc chưa có bằng chứng trực tiếp, mà đặt trạng thái **PENDING** và yêu cầu chạy bổ sung trước quyết định. Không tự suy ra tính năng từ tài liệu bằng cách gán điểm tối đa.

### 14.2. Điều kiện “gate” của yêu cầu trọng yếu

Hội đồng có thể quy định các tiêu chí **không được bù bằng điểm trung bình**, ví dụ:

- Chặn ghi hóa đơn vượt số lượng nhận khi dung sai bằng 0.
- Chặn gửi trùng khiến phát sinh công nợ hoặc tồn kho hai lần.
- Phân quyền tách người yêu cầu, xác minh và người phê duyệt thay đổi nhà cung cấp/tài khoản.
- Đối soát dữ liệu, công nợ và số liệu khóa sổ theo tiêu chí nghiệp vụ.

Trạng thái **DOC-ONLY** ở một gate là lý do cần thử tiếp, không phải cơ sở để tuyên bố toàn bộ nền tảng đạt hoặc không đạt. Nếu thử fail, ghi rủi ro và phương án cấu hình/khắc phục, yêu cầu chạy lại nếu cần.

## 15. Quản lý sai lệch môi trường và khả năng tái hiện

Hai hệ thống có thể cùng ra số **60/40/6.000.000** nhưng khác đáng kể về cấu hình, can thiệp thủ công hoặc mức tự động hóa. Vì vậy ngoài số đúng phải lưu:

- Hệ thống đã dùng **chức năng chuẩn**, **cấu hình được hỗ trợ**, **tùy biến**, **tích hợp** hay **nhập tay**.
- Ai thao tác, thao tác mất bao nhiêu bước, có phê duyệt và dấu vết hay không.
- Có cần bổ sung add-on hoặc bản quyền nào; ai chịu vận hành và sửa lỗi.
- Điều kiện dữ liệu đầu vào: mã hàng, đơn vị tính, kho, trạng thái PO, nhận hàng và chính sách hóa đơn.
- Có chạy bằng quyền thực tế của nhân viên mua, kho và kế toán hay quyền quản trị viên.
- Có ảnh hưởng đến nâng cấp, đóng kỳ, bảo trì và kiểm thử hồi quy hay không.

**Số liệu giống nhau không đồng nghĩa hành vi kiểm soát giống nhau.** Nếu hệ thống A tự hạn chế số hóa đơn còn hệ thống B chỉ hiển thị khuyến cáo rồi cho phép người dùng bỏ qua, hai hệ thống cần được chấm khác theo yêu cầu kiểm soát, dù người trình diễn cuối cùng đều nhập 6.000.000.

### 15.1. Kiểm soát thay đổi của kịch bản

Mỗi lần sửa script hoặc dữ liệu cần một phiên bản mới và lý do. Khi phát hiện yêu cầu đã định nghĩa chưa rõ (ví dụ “hóa đơn theo lượng nhận” nhưng chưa quy định mức dung sai), chủ quy trình phải chốt lại trước khi chạy lại so sánh. Chỉ so trực tiếp các kết quả được tạo dưới **cùng yêu cầu và chính sách**; nếu dùng bản tiêu chí khác, báo cáo phải gắn cờ không tương đương.

## 16. Vai trò và quyền phê duyệt trong lab

| Vai trò | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Chủ quy trình mua hàng/kho/kế toán** | Phê duyệt yêu cầu, chính sách hóa đơn, kết quả kỳ vọng và xác nhận nghiệp vụ | Ký đạt khi chưa xem chứng từ liên quan |
| **Đầu mối lab / PMO** | Khóa script và bộ dữ liệu, quản lý lịch, evidence ID, biên bản, độ phủ và issue | Tự biến lời hứa thành LAB-PASS |
| **Người cấu hình/tư vấn đối tác** | Chuẩn bị sandbox, nêu cách cấu hình, thao tác và giải thích hạn chế | Giấu tùy biến hoặc cấu hình phụ trợ |
| **Người kiểm thử độc lập** | Theo dõi, đối chiếu thực tế với kỳ vọng, lưu log và ghi sai lệch | Chép kết quả dự kiến vào cột thực tế |
| **IT/tích hợp và bảo mật** | Xác nhận phiên bản, môi trường, quyền, giao diện và tính truy vết | Xem kết quả nhập kho rồi suy ra bảo mật/tích hợp đã đạt |
| **Hội đồng lựa chọn / chủ dự án** | Quyết định mức bằng chứng chấp nhận được và yêu cầu chạy bổ sung | Chốt kết luận cả nền tảng chỉ từ một ca |

Khi ghi chữ ký, nên tách **người thực hiện**, **người quan sát** và **người chấp nhận tiêu chí**. Những người này có thể cùng tham gia buổi lab nhưng không mặc nhiên cùng quyền phê duyệt.

## 17. Chuyển bằng chứng lab sang fit–gap và kế hoạch triển khai

Một kết quả lab có giá trị khi được đưa vào quyết định tiếp theo, thay vì nằm riêng ở thư mục ảnh.

| ID | Nguồn đánh giá | Kết luận hợp lệ lúc này | Tác động công việc kế tiếp |
| --- | --- | --- | --- |
| REQ-01 | TEST-TM08-01 | Nếu LAB-PASS: PO-08 tạo đúng 100 và 10.000.000 tại cấu hình đã thử | Ghi cấu hình chuẩn, chuyển yêu cầu vào thiết kế và UAT |
| REQ-02 | TEST-TM08-01 | Nếu LAB-PASS: GR-81 ghi 60, còn 40 | Chốt cách ánh xạ GR/lô/kiện và ca SIT/UAT |
| REQ-03 | TEST-TM08-01 + TEST-TM08-02 | Chỉ LAB-PASS khi đủ bằng chứng 6.000.000 và chặn 61 chiếc theo dung sai 0 | Ghi quy tắc hóa đơn, phân quyền, kiểm thử hồi quy |
| REQ-04 | DOC hoặc DEMO | Chưa chạy môi trường thực tế: tạm DOC-ONLY/DEMO-ONLY | Lập PoC hoặc test bổ sung, ước lượng công cấu hình |
| REQ-05 | Chưa có nguồn | NOT-TESTED | Chỉ định owner, lịch, dữ liệu, cách thu thập bằng chứng |

Khi kết quả LAB-PASS được chuyển sang môi trường khác, phiên bản khác hoặc kỳ dữ liệu khác, cần cân nhắc **kiểm thử hồi quy**. Khả năng đáp ứng đã chứng minh trong sandbox lựa chọn giải pháp chưa bảo đảm tích hợp, phân quyền và migration ở hệ thống triển khai cuối cũng đúng.

### 17.1. Quy trình quản lý phát hiện

1. **Phát hiện:** tạo mã ISSUE-TM08-... gắn requirement, test, bằng chứng, phiên bản.
2. **Phân loại:** sai dữ liệu chuẩn bị, sai cấu hình, lỗi sản phẩm, thiếu module, gap quy trình, quyền hay chưa rõ nguyên nhân.
3. **Phân tích:** nhà cung cấp nêu giải pháp, công sức, phụ thuộc và giới hạn; owner nghiệp vụ kiểm tra có đáp ứng kết quả mong muốn không.
4. **Quyết định:** chấp nhận cấu hình, yêu cầu PoC, đăng ký tùy biến, chọn workaround hoặc loại theo tiêu chí đã duyệt.
5. **Kiểm chứng lại:** chạy cùng script hoặc phiên bản mới được chấp thuận, lưu lịch sử lần fail và lần pass.
6. **Chuyển giao:** giữ bảng liên kết requirement → fit–gap → cấu hình/tùy biến → SIT/UAT → nghiệm thu.

## 18. Bài thực hành: gắn nhãn đúng cho hồ sơ đối chứng

### 18.1. Đề bài

Nhóm lựa chọn ERP của TM01 chuẩn bị so **Odoo với ERPNext**, rồi sẽ dùng lại dữ liệu với **SAP hoặc Dynamics** sau khi xác định chính xác sản phẩm và phiên bản. Mỗi bên được giao **TEST-TM08-01** theo dữ liệu PO-08, GR-81, HH-08. Trong ngày rà soát, nhóm nhận bốn bộ thông tin **giả định** sau:

| Hồ sơ | Thông tin nhóm nhận được |
| --- | --- |
| **A** | Có ảnh PO-08 và GR-81 trong sandbox X, thấy “đã nhận 60”, “còn 40”, mã chứng từ và giờ chạy; **không có ảnh/mã hóa đơn** |
| **B** | Có đường dẫn tài liệu nhà cung cấp về chính sách lập hóa đơn theo hàng nhận, ghi phiên bản và điều kiện cấu hình; **chưa chạy TM-08** |
| **C** | Tư vấn demo thao tác nhận hàng một phần với hàng hóa **khác HH-08**, không công bố cấu hình và chưa cung cấp log |
| **D** | Một email khẳng định có thể tự động chặn hóa đơn trùng và nhận hàng trùng, **không có test hoặc tài liệu kỹ thuật** |

Hãy tự làm:

1. Gắn mã **nguồn bằng chứng** LAB/DEMO/DOC/CLAIM/NONE cho từng hồ sơ.
2. Cho biết **REQ-01, REQ-02, REQ-03** có thể kết luận đến đâu khi dùng từng hồ sơ. Hãy xác định điều gì **chưa được phép kết luận**.
3. Viết hai câu kết luận đúng về **Hồ sơ A** và **Hồ sơ B**; nêu hạn chế của chúng.
4. Tính giá trị đơn mua, giá trị đã nhận, lượng còn mở và giá trị được phép lập hóa đơn theo chính sách của bài.
5. Đề xuất tối thiểu **hai bằng chứng cần bổ sung** trước khi đánh dấu LAB-PASS cho toàn bộ TEST-TM08-01.
6. Nếu nhà cung cấp X nói “dữ liệu demo khác nhưng tính năng tương đương”, nhóm cần ghi trạng thái gì và kiểm chứng thế nào?
7. Đề xuất cách mở rộng đối chứng sang sản phẩm SAP/Dynamics mà vẫn giữ khả năng so sánh.

### 18.2. Tự đối chiếu

**Hồ sơ A:** nguồn **LAB** nếu đúng là nhóm đã chạy và lưu nguồn môi trường; có thể đánh dấu **LAB-PASS riêng REQ-02** nếu số 60/40, liên kết PO–GR và tiền điều kiện đều đủ, còn **REQ-03 chưa được chứng minh**. Chỉ từ ảnh không nên kết luận đã hạch toán IV-81. Nếu thiếu cấu hình hoặc nguồn ảnh không xác thực, hạ về **LAB-PARTIAL**.

**Hồ sơ B:** nguồn **DOC**, trạng thái **DOC-ONLY** cho điều được tài liệu mô tả. Chưa cho phép ghi “TM-08 chạy đạt”. Cần kiểm tra phiên bản và cấu hình thực tế.

**Hồ sơ C:** **DEMO-ONLY**, không phải LAB-PASS cho TM-08; yêu cầu chạy lại PO-08/GR-81 trên môi trường xác định hoặc đánh dấu phép so sánh chưa đồng nhất.

**Hồ sơ D:** **CLAIM-ONLY**, không cho điểm kiểm chứng kiểm soát trùng. Cần ca lỗi gửi trùng/bản nháp vượt lượng nhận có ID và chứng từ.

**Số học:** PO-08 = **100 × 100.000 = 10.000.000 đồng**; GR-81 = **60 × 100.000 = 6.000.000 đồng**; còn **40 chiếc** tương ứng **4.000.000 đồng**; trong chính sách bài thử, hóa đơn đủ điều kiện tại điểm dừng là **6.000.000 đồng**, chưa suy ra đã ghi sổ nếu chưa chạy IV-81.

**Bằng chứng bổ sung:** cấu hình theo hàng đã nhận, chứng từ/hình nhập 60 và trạng thái PO 40; màn hình giới hạn hóa đơn hoặc IV-81 đúng 6.000.000 và dấu vết sổ nếu kết luận ghi sổ; người kiểm xác nhận. Khi mở rộng sang SAP/Dynamics, ghi đúng sản phẩm/phiên bản và ánh xạ ID nội bộ, giữ **cùng script, giá, lượng, thời điểm, chính sách, kỳ, quyền và điểm dừng**.

## 19. Mẫu sổ đối chứng dùng ngay

| Trường | Ví dụ khởi tạo – chưa có kết quả thực thi |
| --- | --- |
| Mã ca / nguồn dữ liệu | TEST-TM08-01 / PRACTICE_CONTEXT thuong-mai |
| Mô tả | PO-08 nhận một phần và lập hóa đơn theo hàng đã nhận |
| Ngày nghiệp vụ | 02/06 PO, 04/06 GR-81 |
| Công ty / kho / đối tác | TM01 / K01 / NCC-08 |
| Hàng và đơn giá | HH-08, chiếc, 100.000 VND |
| Kỳ vọng PO | 100 chiếc, 10.000.000 VND |
| Kỳ vọng GR | 60 chiếc, lô L8, kiện HU-81, vị trí A01 |
| Kỳ vọng còn mở | 40 chiếc, 4.000.000 VND |
| Kỳ vọng hóa đơn đủ điều kiện | 60 chiếc, 6.000.000 VND, thuế 0 |
| Sản phẩm / phiên bản / edition | **Chờ điền sau khi xác nhận môi trường** |
| Tham số hóa đơn | **Chờ ghi cấu hình thực tế** |
| Kết quả quan sát | **Để trống đến khi chạy** |
| Evidence ID / đường dẫn | **Để trống đến khi có chứng từ/log** |
| Nguồn bằng chứng | **NONE**, sau đó LAB/DEMO/DOC... |
| Trạng thái | **NOT-TESTED**, cập nhật theo chứng cứ |
| Fit–gap và rủi ro | **Chưa kết luận** |
| Người chạy / người xác nhận / thời điểm | **Chờ ghi sau khi thực hiện** |

Mỗi dòng tiêu chí REQ-01/02/03 cần có bản ghi riêng trong bảng thực tế. Nếu nhiều lần chạy trên cùng một nền tảng, ghi **run ID khác nhau** và liên kết đến cùng test case; không ghi đè lần thử trước.

## 20. Checklist trước khi hội đồng ký kết luận so sánh

- [ ] Bảng đánh giá phân biệt rõ **yêu cầu**, **kỳ vọng**, **số quan sát**, **nguồn** và **kết luận**.
- [ ] Có nhãn **LAB-PASS/LAB-FAIL/LAB-PARTIAL/DEMO-ONLY/DOC-ONLY/CLAIM-ONLY/NOT-TESTED** cho từng tiêu chí.
- [ ] Đã giữ đúng dữ liệu **TM01, K01, PR-08, PO-08, GR-81, NCC-08, HH-08**, tháng 06/2026, VND và giá 100.000/chiếc.
- [ ] Tại GR-81 có đúng tiêu chí **100 đặt, 60 nhận, 40 còn mở, 6.000.000 đồng đủ điều kiện**; số thực tế chỉ ghi sau khi chạy.
- [ ] Có bằng chứng cấu hình **lập hóa đơn theo lượng nhận**; không suy ra từ tính năng mô tả chung.
- [ ] Chứng từ thử nghiệm có mã, phiên bản, thời điểm, quyền, log và người xác nhận; có thể truy ngược.
- [ ] Trạng thái của Odoo và ERPNext được đánh riêng; mở rộng sang SAP/Dynamics vẫn dùng cùng dữ liệu và điều kiện.
- [ ] Không gán DOC-ONLY nếu chưa có nguồn tài liệu; không gán LAB-PASS nếu chưa có phép thử với chứng từ.
- [ ] Các nhánh độc lập (61 chiếc IV-81, HOLD-08, POS/WEB, PAY-08, thuế, giao dịch nội bộ, vốn lưu động) được reset và có test ID riêng.
- [ ] Phần fit–gap ghi rõ chức năng chuẩn, cấu hình, tùy biến, tích hợp, workaround và chi phí/rủi ro.
- [ ] Không gộp tỷ lệ đạt trong số ca đã thử với tỷ lệ đáp ứng trên toàn bộ danh sách yêu cầu.
- [ ] Các tiêu chí bắt buộc chưa được chứng minh có owner, hạn kiểm chứng và phương án PoC/test bổ sung.
- [ ] Kết quả được liên kết với thiết kế, SIT, UAT, di chuyển/đối soát dữ liệu và điều kiện nghiệm thu sau này.

**Nguyên tắc kết luận:** một nhà cung cấp **viết rằng có thể làm**, một tư vấn viên **trình diễn rằng có thể làm**, và một nhóm dự án **tái hiện được kết quả với dữ liệu, cấu hình, quyền và chứng từ kiểm chứng** là ba mức bằng chứng khác nhau. Với TM-08, chỉ khi hồ sơ thật thể hiện đầy đủ PO-08, GR-81 và quy tắc hóa đơn tại mốc 60/40/6.000.000 mới có cơ sở ghi đạt phép thử tương ứng. Mọi tuyên bố còn dựa trên tài liệu phải được đánh dấu **DOC-ONLY** và chuyển thành hành động thử rõ ràng trước khi dùng làm kết luận lựa chọn ERP.
