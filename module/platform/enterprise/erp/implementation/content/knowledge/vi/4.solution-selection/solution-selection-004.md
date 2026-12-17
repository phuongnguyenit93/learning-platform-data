# Kịch bản demo bằng dữ liệu và ngoại lệ nghiệp vụ thực

## 1. Mục đích của một buổi demo ERP có giá trị đánh giá

Trong giai đoạn **lựa chọn giải pháp** của dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp cần đánh giá khả năng đáp ứng của phần mềm trước khi cam kết mua, cấu hình và triển khai. Một bản demo chỉ trình diễn màn hình đẹp, nhập một đơn hàng đơn giản rồi xuất báo cáo thường chưa đủ để xác nhận phần mềm có thể vận hành đúng trong môi trường thực tế.

Một **kịch bản demo có cấu trúc** là tài liệu yêu cầu nhà cung cấp thực hiện một chuỗi thao tác xác định trước với **bộ dữ liệu gần với thực tế doanh nghiệp**, bao gồm các tình huống bình thường và **ngoại lệ đã từng xảy ra**. Mỗi kịch bản có đầu vào, vai trò thao tác, điểm kiểm soát, kết quả kỳ vọng và bằng chứng quan sát được. Nhờ đó, nhiều giải pháp được so sánh trên cùng một bài toán.

Trong phạm vi triển khai ERP, kịch bản phải cho thấy mối liên hệ giữa **nghiệp vụ, kiểm soát, dữ liệu và kỹ thuật**: từ khảo sát chênh lệch (fit–gap), khả năng cấu hình và tích hợp, phân quyền, chuyển đổi dữ liệu, kiểm thử liên phòng ban đến vận hành sau Go-live.

### Kết quả học tập

Sau khi học, người đọc có thể:

1. Chuyển yêu cầu nghiệp vụ và các ngoại lệ thực tế thành bài demo có thể tái hiện, quan sát và chấm điểm.
2. Chọn, ẩn danh và kiểm soát bộ dữ liệu demo mà vẫn giữ được quan hệ nghiệp vụ, tính toán và khả năng đối soát.
3. Viết từng bước demo với điều kiện đầu vào, vai trò, thao tác, kết quả kỳ vọng, bằng chứng và điều kiện không đạt.
4. Đánh giá cách một giải pháp xử lý tình huống sai lệch dữ liệu, kiểm soát công nợ, phân quyền và giao tiếp với hệ thống khác.
5. Tổng hợp phát hiện thành bảng fit–gap, chấm điểm có giải thích và những câu hỏi cần kiểm chứng trong bước lựa chọn/triển khai tiếp theo.

## 2. Vì sao không nên chấm điểm theo demo bán hàng có sẵn?

Nhà cung cấp thường chuẩn bị dữ liệu đã được làm sạch, luồng thao tác ngắn và các tình huống thành công. Cách này hữu ích để xem giao diện và chức năng tổng quan, nhưng dễ che khuất các câu hỏi quyết định:

- Khi hàng nhận ít hơn đơn mua hoặc bị kiểm tra chất lượng từ chối, hệ thống có chặn thanh toán sai hay không?
- Khi khách hàng vượt hạn mức công nợ hoặc tồn kho không đủ, hệ thống chặn, phân quyền xử lý và lưu dấu vết thế nào?
- Khi dữ liệu khách hàng bị trùng hoặc hóa đơn không đối soát được, hệ thống báo lỗi gì và ai được sửa?
- Khi người dùng có hai vai trò xung đột, kiểm soát phân tách nhiệm vụ (Segregation of Duties – SoD) có phát hiện được không?
- Khi tích hợp trả lỗi, gửi lại hoặc gửi trùng một thông điệp, có phát sinh giao dịch trùng và có thể truy vết không?
- Khi đổi cấu hình, làm thêm trường hay tùy biến, cách nâng cấp, kiểm thử, vận hành và chi phí bị ảnh hưởng ra sao?

**Đánh giá giải pháp** và **nghiệm thu hệ thống đã triển khai** có mục tiêu khác nhau. Demo trong lựa chọn giải pháp nhằm kiểm chứng mức độ phù hợp và các giả định của nhà cung cấp; không thay thế thiết kế chi tiết, SIT (kiểm thử tích hợp), UAT (kiểm thử chấp nhận người dùng), kiểm thử tải hoặc ký nghiệm thu sau triển khai.

## 3. Nguyên tắc thiết kế: từ bằng chứng thực tế đến một ca demo công bằng

Một kịch bản đáng tin cậy cần đáp ứng đồng thời sáu nguyên tắc.

| Nguyên tắc | Cách áp dụng | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Tiêu biểu** | Chọn quy trình trọng yếu và ngoại lệ có tần suất hoặc tác động đáng kể | Trường hợp này phản ánh cách doanh nghiệp thực sự làm việc không? |
| **Xuyên phòng ban** | Chạy từ giao dịch gốc đến kho, công nợ, kế toán và báo cáo | Hệ thống có giữ nhất quán dữ liệu qua các phân hệ không? |
| **Có thể tái hiện** | Chốt bộ dữ liệu, vai trò, điều kiện khởi tạo và thứ tự thao tác | Nhà cung cấp thứ hai có thể thực hiện cùng bài toán không? |
| **Có thể quan sát** | Định nghĩa trước đầu ra, màn hình, thông báo, bút toán và nhật ký cần xem | Người chấm có đủ bằng chứng để phân biệt “đạt” và “được giải thích là đạt” không? |
| **Có kiểm soát** | Dùng dữ liệu đã ẩn danh, tài khoản mẫu và môi trường thử | Có ngăn rò rỉ dữ liệu, lạm quyền và tác động lên hệ thống thật không? |
| **Trung lập công nghệ** | Mô tả kết quả nghiệp vụ mong muốn, tránh áp đặt thao tác của một sản phẩm cụ thể | Tiêu chí có vô tình ưu ái giao diện hay thuật ngữ của một hãng không? |

Không phải mọi trường hợp đều phải trình diễn trực tiếp toàn bộ trong một buổi họp. Đối với tích hợp phức tạp, dữ liệu lớn hay kiểm thử tải, có thể yêu cầu **proof of concept (PoC)** riêng, nhưng phải ghi rõ trường hợp chưa được chứng minh và điều kiện kiểm chứng tiếp theo. Không chấm một lời hứa “có thể phát triển” như chức năng đã có.

## 4. Thu thập nhu cầu và ngoại lệ từ đâu?

Thông thường nhóm lựa chọn giải pháp có thể lấy đầu vào từ:

1. **Chủ quy trình:** mô tả mục tiêu, quy tắc phê duyệt, trách nhiệm và các điểm bất đồng giữa các phòng ban.
2. **Nhân viên thực thi và key user:** chỉ ra đường đi thực tế, thao tác ngoài hệ thống, file Excel phụ trợ, việc phải sửa tay và các ngoại lệ lặp lại.
3. **Chủ dữ liệu:** cung cấp cấu trúc master data, các mã trùng, đơn vị tính khác nhau, số dư và cách đối soát.
4. **CNTT và tích hợp:** mô tả hệ thống nguồn/đích, giao diện, quy tắc gửi lại, tần suất đồng bộ và lỗi từng xảy ra.
5. **Kế toán, kiểm soát nội bộ và an toàn thông tin:** chỉ ra đối chiếu chứng từ, SoD, giới hạn phê duyệt, kiểm toán và lưu vết.
6. **Bộ phận hỗ trợ vận hành:** nêu các sự cố cần phát hiện và xử lý sau Go-live, thời gian phục hồi và khả năng hỗ trợ.

Điều cần thu thập là **sự kiện và quy tắc**, không chỉ ý kiến chung. Thay vì “xử lý nhập kho tốt”, nên ghi: “Trong tháng gần nhất, có các lần nhận một phần đơn mua và hàng không đạt kiểm tra chất lượng; hóa đơn nhà cung cấp có thể đến trước khi kho xác nhận số lượng chấp nhận; hệ thống phải hỗ trợ xử lý phần chênh lệch theo chính sách phê duyệt”.

### 4.1. Mẫu phiếu thu thập ngoại lệ thực tế

| Trường | Nội dung cần ghi |
| --- | --- |
| Mã ngoại lệ | Mã nội bộ riêng, ví dụ EX-P2P-01 |
| Quy trình và đơn vị | Mua hàng đến thanh toán (Procure-to-Pay), mua hàng/kho/kế toán |
| Tình huống kích hoạt | Nhận hàng thiếu, hàng lỗi, hóa đơn vượt số lượng đã chấp nhận |
| Quy tắc hiện hành | Ai lập biên bản, ai được phê duyệt chênh lệch, khi nào được thanh toán |
| Tần suất/tác động | Số lần, thời gian xử lý hoặc giá trị ảnh hưởng; lấy từ chứng cứ có thể xác minh |
| Dữ liệu cần có | Đơn mua, biên bản nhận, kết quả QC, hóa đơn, tồn kho và bút toán |
| Kết quả đúng | Trạng thái và số liệu mong muốn, cách cảnh báo, người được phép xử lý |
| Điểm chưa rõ | Quy tắc cần chủ quy trình chốt trước demo |
| Bằng chứng nguồn | Quy trình, biên bản sự cố, dữ liệu đã được phép dùng; hạn chế thông tin nhạy cảm |

Nếu doanh nghiệp chưa có định nghĩa thống nhất cho một ngoại lệ, phải ghi đó là **quyết định nghiệp vụ đang mở**. Không dùng tranh cãi chưa giải quyết làm lý do chấm sai một sản phẩm; có thể đưa hai quy tắc hợp lệ vào phần thử cấu hình và chấm mức linh hoạt.

## 5. Chuẩn bị bộ dữ liệu: thực nhưng an toàn, nhất quán và đủ khó

“Dữ liệu thực” trong demo có nghĩa là **đại diện đúng đặc điểm và vấn đề của hoạt động kinh doanh**, không có nghĩa là gửi nguyên cơ sở dữ liệu sản xuất cho mọi nhà cung cấp. Ưu tiên dữ liệu được trích có kiểm soát rồi **khử định danh hoặc tổng hợp**, giữ nguyên cấu trúc quan hệ và tính chất lỗi cần kiểm chứng. Nếu không được phép chia sẻ, dùng dữ liệu tổng hợp mô phỏng dựa trên quy tắc thực tế và nêu rõ mức độ đại diện.

### 5.1. Bộ dữ liệu tối thiểu

| Nhóm dữ liệu | Ví dụ thuộc tính quan trọng | Tình huống muốn thử |
| --- | --- | --- |
| Hệ thống tổ chức | Công ty, chi nhánh, phòng ban, kho, kỳ kế toán | Giao dịch giữa nhiều đơn vị, giới hạn xem dữ liệu |
| Danh mục vật tư/hàng hóa | Mã, đơn vị tính, nhóm thuế theo cấu hình, lô/hạn dùng nếu có | Đơn vị tính khác nhau, mã trùng, yêu cầu truy xuất lô |
| Đối tác | Mã khách hàng/nhà cung cấp, điều kiện thanh toán, hạn mức, trạng thái | Trùng hồ sơ, nhà cung cấp bị khóa, khách vượt hạn mức |
| Tồn kho đầu kỳ | Mã kho, mã vật tư, số lượng khả dụng, số lượng đang giữ, lô | Thiếu hàng, hàng bị phong tỏa, kiểm kê lệch |
| Chứng từ mua–bán | Đơn mua, đơn bán, nhận/xuất, trả hàng, hóa đơn, thanh toán | Giao một phần, hóa đơn lệch, hủy/đảo giao dịch |
| Tài chính | Sổ cái, công nợ, số dư, bút toán, kỳ khóa sổ | Đối soát, kỳ đã khóa, sai lệch số dư |
| Quyền truy cập | Vai trò, phạm vi dữ liệu, giới hạn phê duyệt | Chặn giao dịch trái quyền, thử SoD |
| Tích hợp | Mã thông điệp, mã tham chiếu nguồn, trạng thái, lần gửi | Gửi trùng, gửi lại, gián đoạn và đối soát hai đầu |

Mỗi bộ dữ liệu có **mã phiên bản**, ngày chốt, người sở hữu và tài liệu từ điển trường. Khi đổi dữ liệu giữa các lần demo phải ghi lại phiên bản để tránh so sánh trên điều kiện khác nhau.

### 5.2. Bảo vệ dữ liệu trong demo

- Chỉ trích những trường cần thiết; **không dùng** mật khẩu, khóa API sản xuất, dữ liệu thẻ thanh toán hay thông tin cá nhân không liên quan.
- Đổi tên người, số điện thoại, email, tài khoản ngân hàng, mã định danh và các thông tin nhạy cảm theo quy định của doanh nghiệp; kiểm tra cả cột ẩn, ghi chú, file đính kèm, log và dữ liệu xuất ra.
- Nếu thay mã định danh, phải dùng bảng ánh xạ ổn định để các chứng từ vẫn liên kết chính xác; không tạo hai khách hàng khác nhau có cùng mã mới vì lỗi ẩn danh.
- Khi cần giữ đặc điểm của dữ liệu (ví dụ một khách hàng có nhiều địa chỉ, đơn vị tính biến đổi, mã sản phẩm cũ), bảo toàn **quy luật và trường hợp biên**, không cần giữ danh tính thật.
- Phân quyền người nhận, áp dụng điều kiện bảo mật phù hợp, lưu trong môi trường demo được phê duyệt, chốt thời hạn lưu/xóa và người xử lý dữ liệu.
- Chốt kỳ kế toán và quy tắc làm tròn/thuế/tỷ giá trong kịch bản. Các ví dụ tiền bên dưới dùng **giá trị trước thuế** để làm rõ phép đối soát và không nhằm mô tả quy tắc thuế áp dụng cho doanh nghiệp cụ thể.

### 5.3. Kiểm tra tính nhất quán trước buổi demo

1. Mã hàng và đối tác trên chứng từ có tồn tại trong master data.
2. Đơn mua, biên bản giao, kết quả QC và hóa đơn cùng tham chiếu giao dịch gốc.
3. Số tồn kho, công nợ và số dư đầu kỳ có thể đối soát trước khi chạy; ngoại lệ “cố ý sai” được gắn nhãn trong đề.
4. Vai trò và quyền người dùng khớp với quy tắc phê duyệt.
5. Trạng thái ban đầu được chụp lại hoặc có thể đặt lại để các nhà cung cấp chạy cùng điều kiện.

## 6. Cấu trúc chuẩn của một kịch bản demo

Một kịch bản nên đủ chi tiết để người chấm có thể yêu cầu nhà cung cấp **thực hiện trực tiếp và giải thích kết quả**, nhưng không khóa họ vào một số nút bấm nhất định.

| Trường | Cách viết |
| --- | --- |
| ID / mục tiêu | DEMO-P2P-01 – xử lý nhận thiếu, QC từ chối và hóa đơn lệch |
| Quy trình / mức quan trọng | Procure-to-Pay; bắt buộc nếu là kiểm soát tài chính trọng yếu |
| Vai trò / quyền | Nhân viên mua hàng, thủ kho, QC, kế toán phải trả, người phê duyệt |
| Tiền điều kiện | Đơn mua, số tồn, người dùng và trạng thái hệ thống đã xác định |
| Dữ liệu vào | Mã giao dịch, đơn giá, số lượng, trạng thái, số tham chiếu |
| Các bước | Tạo hoặc chọn chứng từ; nhập sự kiện bình thường và ngoại lệ; xử lý theo đúng vai trò |
| Kết quả kỳ vọng | Số lượng, giá trị, trạng thái, kiểm soát, báo cáo và nhật ký |
| Điểm quan sát | Màn hình thao tác thực, nhật ký, bút toán, giao diện, khả năng truy vết |
| Điều kiện không đạt | Không chặn sai lệch, mất chứng từ liên kết, bỏ qua phân quyền, không đối soát được |
| Bằng chứng & ghi chú | Video/screenshot nếu được phép, mã chứng từ, phiên bản sản phẩm, phát hiện, câu hỏi mở |

### 6.1. Chuyển từ yêu cầu sang bước kiểm chứng

Ví dụ yêu cầu “ERP phải kiểm soát công nợ bán hàng” vẫn quá rộng. Cần chuyển thành tình huống quan sát được: **khách có dư nợ 270 triệu đồng, hạn mức 300 triệu đồng, đơn mới 40 triệu đồng**. Khi tổng mức sử dụng theo **quy tắc tín dụng được công ty xác nhận** đạt 310 triệu đồng và vượt hạn mức 10 triệu đồng, hệ thống phải cảnh báo/giữ đơn, xác định ai được phê duyệt ngoại lệ, và ghi lại lịch sử xử lý. Nếu hệ thống chỉ hiển thị một thông báo nhưng người bán vẫn xuất hàng được mà không có quyền phê duyệt, không thể coi là đáp ứng yêu cầu kiểm soát.

### 6.2. Luồng chấm điểm thực hành

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ, dữ liệu và ngoại lệ thực"] --> B["Chốt script, tiêu chí và mức quan trọng"]
    B --> C["Chuẩn bị bộ dữ liệu demo, quyền và môi trường"]
    C --> D["Nhà cung cấp thực hiện trực tiếp"]
    D --> E["Người chấm ghi kết quả và bằng chứng"]
    E --> F{"Đạt kết quả trong phạm vi chuẩn?"}
    F -- "Có" --> G["Ghi fit: cấu hình chuẩn và điều kiện"]
    F -- "Chưa" --> H["Ghi gap, workaround, tùy biến hoặc PoC"]
    G --> I["Tổng hợp rủi ro, điểm và điều kiện kiểm chứng"]
    H --> I
    I --> J["Quyết định lựa chọn theo thẩm quyền"]
~~~

## 7. Bộ tình huống minh họa xuyên phòng ban

**Lưu ý quan trọng:** dữ liệu bên dưới là **giả định phục vụ học tập**, không phải giao dịch doanh nghiệp đã được cung cấp. Khi áp dụng, thay bằng giao dịch và ngoại lệ có thật đã được xác thực, ẩn danh và cho phép sử dụng. Các tình huống là những phép thử độc lập, không cộng dồn số liệu giữa các kịch bản.

### 7.1. DEMO-P2P-01 – Nhận hàng một phần, từ chối QC và hóa đơn vượt lượng được chấp nhận

**Mục tiêu:** kiểm chứng chuỗi mua hàng → nhận hàng → kiểm tra chất lượng → đối chiếu hóa đơn → công nợ và sổ cái, nhất là trường hợp các số lượng không giống nhau.

**Dữ liệu giả định trước thuế:**

| Trường | Giá trị |
| --- | --- |
| Nhà cung cấp | NCC-012 (mã mẫu) |
| Đơn mua | PO-2609-017 |
| Vật tư | VT-006, đơn vị tính: cái |
| Số lượng đặt | 200 cái |
| Đơn giá | 1.250.000 đồng/cái |
| Giá trị đơn mua | 250.000.000 đồng |
| Số lượng giao đợt 1 | 120 cái |
| QC từ chối | 5 cái |
| Số lượng được chấp nhận sau QC | 115 cái |
| Hóa đơn nhà cung cấp gửi | 120 cái, giá trị 150.000.000 đồng |
| Giá trị tương ứng lượng được chấp nhận | 143.750.000 đồng |
| Phần chênh lệch cần xử lý | 5 cái, giá trị 6.250.000 đồng |

**Các bước yêu cầu nhà cung cấp trình diễn:**

1. Người mua hàng tạo hoặc mở đơn PO-2609-017, thể hiện người phê duyệt và lịch sử thay đổi đơn.
2. Thủ kho ghi nhận giao đợt 1 là 120 cái; hệ thống giữ tham chiếu đến đơn gốc và lượng còn chờ.
3. QC ghi nhận 5 cái không đạt, xác định hàng đang cách ly/chờ trả và **không đưa vào số lượng khả dụng** khi chưa được xử lý hợp lệ.
4. Kế toán nhập hóa đơn tương ứng 120 cái. Hệ thống xử lý sự không khớp giữa hóa đơn và lượng hàng được phép chấp nhận theo **chính sách đối chiếu ba bên** mà doanh nghiệp đã xác nhận.
5. Người có thẩm quyền xử lý ngoại lệ (ví dụ trả hàng, yêu cầu chứng từ điều chỉnh, hoặc quyết định khác được chính sách cho phép); người không có quyền thử thực hiện cùng thao tác để kiểm tra phân quyền.
6. Người chấm xem trạng thái PO, tồn kho, chứng từ QC, hóa đơn, công nợ và dấu vết quyết định.

**Kết quả kỳ vọng:** xác định rõ 115 cái đã chấp nhận, 5 cái đang xử lý ngoại lệ, không ghi 120 cái là tồn khả dụng nếu 5 cái chưa đạt; không thanh toán phần giá trị 6.250.000 đồng như đã được chấp nhận khi chưa xử lý đúng chính sách. Nếu cơ chế kế toán có ghi nhận tạm thời hoặc tài khoản treo, nhà cung cấp phải trình bày bút toán, trạng thái kiểm soát và cách đối soát. Sau đợt này, số lượng **chưa được chấp nhận** so với đơn đặt ban đầu là 85 cái (200 − 115), trong đó 5 cái có lịch sử đã giao nhưng bị từ chối.

**Ngoại lệ bổ sung để thử trực tiếp:** đổi giá trên hóa đơn mà chưa đổi PO; lập hóa đơn trùng; QC đảo kết quả trước khi kế toán chốt; hàng trả cho nhà cung cấp bị giao lại. Người chấm cần phân biệt phần mềm tự kiểm soát, quy trình cần cấu hình, và thao tác xử lý ngoài hệ thống.

### 7.2. DEMO-O2C-01 – Vượt hạn mức tín dụng và giao hàng một phần

**Mục tiêu:** xem ERP phối hợp giữa bán hàng, kế toán công nợ, kho và người phê duyệt trong điều kiện có nhiều ràng buộc cùng lúc.

| Trường | Giá trị giả định |
| --- | --- |
| Khách hàng | KH-025 |
| Hạn mức công nợ | 300.000.000 đồng |
| Dư nợ được tính vào hạn mức trước đơn mới | 270.000.000 đồng |
| Đơn hàng mới | SO-2609-031, 20 sản phẩm SP-010 |
| Đơn giá trước thuế | 2.000.000 đồng/sản phẩm |
| Giá trị đơn mới | 40.000.000 đồng |
| Mức sử dụng tín dụng sau khi xét đơn (giả định tính toàn bộ đơn) | 310.000.000 đồng |
| Giá trị vượt hạn mức | 10.000.000 đồng |
| Tồn kho khả dụng | 12 sản phẩm |
| Lượng thiếu để giao đủ | 8 sản phẩm |

**Các bước:**

1. Nhân viên bán hàng nhập đơn 20 sản phẩm; hệ thống kiểm tra hạn mức theo quy tắc đã cấu hình.
2. Quan sát cảnh báo hoặc trạng thái giữ đơn khi 310 triệu đồng vượt giới hạn 300 triệu đồng; kiểm tra hệ thống có cho phép người bán tự bỏ chặn không.
3. Người có thẩm quyền tín dụng thực hiện một trong các phương án hợp lệ: không duyệt, yêu cầu thanh toán trước hoặc phê duyệt ngoại lệ có ghi lý do, thời hạn và nhật ký.
4. Với nhánh đơn đã được phép xử lý, bộ phận kho thử giao một phần 12 sản phẩm; phần 8 sản phẩm còn thiếu phải được giữ ở trạng thái chờ giao/backorder hoặc phương thức được quy định.
5. Trình diễn hóa đơn và cập nhật công nợ theo **giao dịch thực tế được phép ghi nhận**, không mặc nhiên xuất hóa đơn cho cả 20 sản phẩm khi mới giao 12.
6. Người chấm xem ai duyệt hạn mức, số tồn trước/sau, lịch sử giao thiếu và đối chiếu đơn–giao hàng–hóa đơn–công nợ.

**Kết quả số học cần giải thích:** giá trị phần giao 12 sản phẩm là **24.000.000 đồng**, phần chưa giao 8 sản phẩm là **16.000.000 đồng** (đều trước thuế). Thời điểm ghi hóa đơn và mức sử dụng tín dụng thực tế phải theo chính sách doanh nghiệp, do đó nhà cung cấp phải nêu rõ cách hệ thống cấu hình và hạch toán từng trường hợp.

**Không đạt kiểm soát** nếu nhân viên không có quyền vẫn tự bỏ trạng thái giữ đơn hoặc không thể truy vết ai cho phép ngoại lệ. **Chưa chứng minh đủ** nếu nhà cung cấp chỉ cho xem một pop-up cảnh báo nhưng không chạy tiếp các bước đến giao hàng và công nợ.

### 7.3. DEMO-INV-01 – Kiểm kê lệch, hàng cách ly và truy xuất nguyên nhân

**Mục tiêu:** kiểm chứng cách ERP xử lý số lượng thực tế không khớp với sổ kho, cùng quyền chỉnh tồn.

**Dữ liệu giả định:** tại kho K-A01, hàng VT-021 có tồn sổ **58 cái**, kiểm kê vật lý **60 cái**, chênh lệch **+2 cái**. Một lô hàng khác có **3 cái đang cách ly** do lỗi chất lượng; doanh nghiệp quy định hàng cách ly không được dùng để đáp ứng đơn bán.

**Các bước:** tạo phiếu kiểm kê; nhập số thực 60; xem cảnh báo lệch; phân công kiểm tra hoặc kiểm đếm lại; yêu cầu người đủ thẩm quyền duyệt điều chỉnh +2; kiểm tra dấu vết hạch toán/định khoản nếu có; tạo đơn xuất yêu cầu 3 cái nhưng chỉ còn hàng cách ly để thử chặn cấp phát. Sau đó tìm một giao dịch theo mã lô hoặc chứng từ nguồn.

**Kết quả kỳ vọng:** chênh lệch +2 được phân biệt với phần hàng cách ly; lịch sử lý do, người lập, người duyệt và ảnh hưởng đến tồn/sổ cái truy vết được. Hàng cách ly không được tự động chuyển thành hàng bán được chỉ do thay đổi một con số tồn. Nếu kiểm đếm lại cho ra số khác, hệ thống cần hỗ trợ quy trình điều chỉnh có kiểm soát thay vì xóa mất dấu vết kiểm kê trước.

### 7.4. DEMO-DATA-01 – Chuyển đổi dữ liệu và đối soát công nợ đầu kỳ

**Mục tiêu:** phân biệt “nạp thành công” với “dữ liệu đúng và đủ để vận hành”.

**Dữ liệu giả định:** hệ thống nguồn có **75 hóa đơn công nợ phải thu** còn mở, tổng giá trị **1.200.000.000 đồng**. Lần nạp thử vào ERP mới có **74 hóa đơn**, tổng **1.175.000.000 đồng**. Chênh **1 hóa đơn**, trị giá **25.000.000 đồng**. Dữ liệu mẫu cũng có một mã khách hàng trùng tên nhưng khác mã nguồn và một chứng từ tham chiếu sai định dạng.

**Các bước:**

1. Hiển thị cấu trúc ánh xạ trường dữ liệu, quy tắc mã khách hàng và thông tin phiên bản dữ liệu nguồn.
2. Chạy hoặc mô phỏng công cụ nạp có thể quan sát được; đưa ra danh sách bản ghi thành công, lỗi, trùng, bị bỏ qua và lý do.
3. Xuất báo cáo đối soát **số bản ghi và tổng giá trị**, từ tổng đến chi tiết chứng từ bị thiếu.
4. Sửa lỗi theo thẩm quyền, thử nạp lại và kiểm tra cơ chế chống tạo trùng các chứng từ đã vào hệ thống.
5. Cho chủ dữ liệu xem bằng chứng trước khi xác nhận, gồm lịch sử xử lý và số liệu đối chiếu sau sửa.

**Kết quả kỳ vọng:** không báo trạng thái “đã đối soát” chỉ vì 74/75 hóa đơn nạp được; phát hiện đúng chênh lệch 25 triệu đồng và hóa đơn liên quan, xử lý trùng/khóa tham chiếu có quy tắc, giữ được khả năng tái hiện lần chạy. Ký xác nhận thuộc **chủ dữ liệu/chủ quy trình**, không phải tự động thuộc kỹ thuật hoặc đối tác.

**Điểm đánh giá fit–gap:** ERP có công cụ nạp dữ liệu sẵn; cần module/phần mềm trung gian; cần viết mã; hay chỉ nhập tay? Khi nhà cung cấp đề nghị xử lý ngoài ERP, phải ghi rõ phương án đối soát và chi phí vận hành lâu dài.

### 7.5. DEMO-SEC-01 – Phân quyền, phân tách nhiệm vụ và nhật ký kiểm toán

**Mục tiêu:** kiểm tra cùng một nghiệp vụ dưới các tài khoản có quyền khác nhau, đặc biệt tại điểm có thể tạo và tự phê duyệt giao dịch gây rủi ro.

**Dữ liệu và vai trò giả định:**

| Vai trò | Quyền được kiểm chứng | Hành vi cần chặn hoặc chuyển phê duyệt |
| --- | --- | --- |
| NV-MUA | Tạo yêu cầu mua và đề nghị chọn nhà cung cấp | Tự phê duyệt yêu cầu vượt thẩm quyền |
| QL-MUA | Phê duyệt đơn mua theo hạn mức | Sửa dữ liệu nhạy cảm sau khi phê duyệt mà không có kiểm soát |
| KT-AP | Nhập hóa đơn nhà cung cấp | Tự tạo/sửa thông tin ngân hàng nhà cung cấp rồi tự thanh toán nếu chính sách cấm |
| QL-TC | Duyệt thanh toán theo phân quyền | Vượt ngưỡng được ủy quyền mà không có cấp duyệt tiếp |
| AUDIT-RO | Xem báo cáo và nhật ký được phép | Sửa giao dịch hoặc xóa nhật ký |

**Các bước:** đăng nhập từng vai trò; thử luồng được phép; cố tạo giao dịch ngoài phạm vi tổ chức; thử kết hợp quyền tạo nhà cung cấp/sửa tài khoản nhận tiền và quyền duyệt thanh toán; thực hiện một phê duyệt hợp lệ; truy xuất nhật ký trước và sau khi sửa dữ liệu.

**Kết quả kỳ vọng:** chính sách truy cập và SoD được thực hiện hoặc cảnh báo theo thiết kế đã thỏa thuận; thao tác nhạy cảm có ghi dấu vết **ai, khi nào, giá trị trước/sau và lý do nếu quy định**. Nếu cần ngoại lệ tạm thời, phải thể hiện người cho phép, thời hạn và kiểm soát bù trừ. Không đưa tài khoản quản trị toàn quyền vào phần thử rồi kết luận quyền của người dùng thông thường là phù hợp.

### 7.6. DEMO-INT-01 – Giao diện gửi lại, lỗi và chống giao dịch trùng

**Mục tiêu:** kiểm chứng ERP và hệ thống ngoài xử lý tình huống mất kết nối hoặc gửi lại bản tin mà không làm nhân đôi giao dịch.

**Dữ liệu giả định:** hệ thống bán hàng gửi đến ERP thông điệp **MSG-00091**, tham chiếu đơn hàng ngoài **EXT-SO-0051**, giá trị **18.000.000 đồng**. Bản tin gửi lần đầu tạo thành công đơn trong ERP nhưng phía gửi không nhận được xác nhận; hệ thống nguồn gửi lại **cùng mã tham chiếu**, nội dung nghiệp vụ không đổi.

**Các bước:** đưa thông điệp qua giao diện tích hợp; giả lập mất ACK hoặc timeout; gửi lại cùng khóa giao dịch; xem log, idempotency key hoặc cơ chế đối chiếu trùng theo thiết kế; gửi bản tin sai mã hàng; xem hàng đợi lỗi/cơ chế xử lý lại; cuối cùng xuất báo cáo đối soát trạng thái nguồn–đích.

**Kết quả kỳ vọng:** giao dịch hợp lệ được ghi nhận **một lần** trong ERP dù gửi lại; lần gửi trùng có phản hồi/ghi log đủ để xác định nguyên nhân và trạng thái. Bản tin sai không bị âm thầm bỏ qua; người trực vận hành có cách tìm, sửa và xử lý lại an toàn. Nếu kiến trúc tích hợp dùng middleware, yêu cầu demo cả phần trách nhiệm của ERP và middleware, không chỉ hiển thị giao diện giả lập.

**Giới hạn của demo:** một lần gửi thử không chứng minh khả năng chịu tải hay phục hồi sau sự cố diện rộng; đưa kiểm thử tải, bảo mật giao tiếp và khả năng giám sát vào PoC/kiểm thử triển khai khi chúng là tiêu chí trọng yếu.

## 8. Cách chạy demo để so sánh công bằng nhiều giải pháp

### 8.1. Trước buổi demo

1. **Chốt phạm vi:** chọn khoảng 5–8 kịch bản đại diện theo rủi ro, không để danh sách vô hạn; phân nhóm “bắt buộc”, “quan trọng”, “ưu tiên”.
2. **Khóa kịch bản và dữ liệu:** gửi cùng bản mô tả mục tiêu, bộ dữ liệu và tiêu chí quan sát cho các nhà cung cấp; bảo đảm quy tắc an toàn thông tin và điều kiện chia sẻ phù hợp.
3. **Thỏa thuận mức chuẩn bị:** cho phép cấu hình thông thường trước buổi demo nhưng yêu cầu nhà cung cấp khai báo thành phần đã cấu hình, tùy biến, tích hợp hay mô phỏng.
4. **Phân vai người chấm:** đại diện nghiệp vụ chấm quy trình, kế toán chấm số liệu, CNTT chấm tích hợp/bảo mật, chủ dữ liệu chấm đối soát, PMO ghi chứng cứ và tổng hợp. Có người điều phối thời gian.
5. **Chốt điều kiện trình diễn:** sản phẩm/phiên bản, môi trường, ngôn ngữ, tài khoản theo vai trò, kết nối cần thiết; thống nhất liệu nhà cung cấp được dùng video hay slide cho phần không chạy được. Video phải được ghi là bằng chứng có giá trị thấp hơn thao tác trực tiếp.
6. **Chuẩn bị biểu mẫu đánh giá:** mỗi yêu cầu có mã, mức trọng yếu, kết quả kỳ vọng và thang điểm; cách chấm được phê duyệt trước khi bắt đầu.

Không yêu cầu từng nhà cung cấp có **màn hình giống nhau**. Hãy yêu cầu họ chứng minh cùng **kết quả nghiệp vụ** và mức độ thực thi bằng giải pháp của họ.

### 8.2. Trong buổi demo

**Nhịp gợi ý cho một phiên 150 phút (điều chỉnh theo quy mô):**

| Thời lượng | Hoạt động | Người chịu trách nhiệm |
| --- | --- | --- |
| 10 phút | Giới thiệu phiên bản giải pháp, môi trường, phạm vi cấu hình đã chuẩn bị | Nhà cung cấp |
| 20 phút | Luồng P2P với ngoại lệ QC/hóa đơn | Chủ quy trình mua hàng, kho, kế toán |
| 20 phút | Luồng O2C với hạn mức tín dụng/giao thiếu | Bán hàng, kế toán, kho |
| 15 phút | Kho/kiểm kê và dấu vết điều chỉnh | Chủ quy trình kho |
| 20 phút | Di chuyển dữ liệu và đối soát | Chủ dữ liệu, CNTT |
| 20 phút | Phân quyền và SoD | CNTT, kiểm soát nội bộ |
| 20 phút | Tích hợp, gửi lại và xử lý lỗi | Trưởng nhóm tích hợp |
| 15 phút | Chạy lại điểm chưa rõ và hỏi nguyên nhân gap | Nhóm đánh giá |
| 10 phút | Tổng kết chứng cứ và câu hỏi mở; không công bố điểm khi chưa đối chiếu | PMO |

Khi trình diễn, yêu cầu **hiện cả trạng thái trước/sau thao tác**; ghi mã giao dịch phát sinh; quan sát tài khoản thực hiện và vị trí lưu nhật ký. Với tình huống ngoại lệ, cần cố tình thực hiện **một thao tác sai** để thấy cơ chế ngăn chặn, rồi xử lý bằng vai trò hợp lệ. Nếu không đủ thời gian, ghi “chưa quan sát” và chuyển sang phần kiểm chứng bổ sung; không tự ghi “đạt”.

### 8.3. Ngay sau buổi demo

- Mỗi người chấm điền nhận xét theo ID kịch bản trước khi trao đổi nhóm để hạn chế hiệu ứng ý kiến số đông.
- PMO đối chiếu những điểm khác biệt lớn, bổ sung bằng chứng và gửi danh sách câu hỏi mở cho nhà cung cấp.
- Chủ quy trình phân biệt **không đáp ứng**, **cần cấu hình**, **cần tùy biến**, **cần tích hợp** và **chưa chứng minh**.
- Nhóm lựa chọn tổng hợp rủi ro triển khai/chi phí vòng đời từ các gap; đề xuất PoC cho các vấn đề trọng yếu còn thiếu bằng chứng.
- Ban ra quyết định sử dụng kết quả demo như **một đầu vào** của lựa chọn giải pháp, cùng năng lực triển khai, tổng chi phí sở hữu (TCO), hỗ trợ vận hành, điều kiện hợp đồng và mức độ phù hợp kiến trúc.

## 9. Ghi nhận fit–gap mà không đánh đồng lời hứa với tính năng

Trong hồ sơ đánh giá, mỗi yêu cầu nên được xếp theo một trạng thái có định nghĩa:

| Trạng thái | Ý nghĩa | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Fit – chuẩn** | Có thể đạt kết quả bằng khả năng sẵn có của sản phẩm | Nhà cung cấp thao tác thành công trong môi trường demo và cho thấy đầu ra |
| **Fit – cấu hình** | Có thể đạt bằng cấu hình sản phẩm được hỗ trợ | Cấu hình thực tế, phạm vi/thời gian thực hiện, tác động đến nâng cấp |
| **Gap – cần tùy biến** | Phải viết mã hoặc sửa hành vi ngoài cấu hình chuẩn | Đặc tả hướng phát triển, chi phí, rủi ro, kiểm thử, phụ thuộc phiên bản |
| **Gap – cần tích hợp** | Cần một hệ thống hoặc middleware khác để đạt kết quả | Sơ đồ giao tiếp, chủ hệ thống, xử lý lỗi, bảo mật, trách nhiệm hỗ trợ |
| **Workaround** | Có quy trình thủ công hoặc ngoài hệ thống thay thế | Đánh giá tải công việc, kiểm soát sai sót, khả năng mở rộng |
| **Chưa chứng minh** | Chỉ được giải thích, trình diễn bằng slide, hoặc buổi demo chưa đủ | Danh sách điều kiện PoC/trình diễn bổ sung và người xác nhận |
| **Không đáp ứng** | Không có đường giải pháp phù hợp với yêu cầu đã chốt | Ghi rõ hạn chế và tác động nghiệp vụ |

**Ví dụ:** nếu nhà cung cấp nói “có thể mở rộng để chống ghi trùng” nhưng chưa cho thấy MSG-00091 gửi lại có tạo thêm giao dịch hay không, ghi **chưa chứng minh** hoặc **gap cần tùy biến** theo đề xuất và bằng chứng; không ghi “fit – chuẩn”.

## 10. Chấm điểm có trọng số và điều kiện loại trừ

Chấm điểm phải phản ánh **mức độ chứng minh** và **tầm quan trọng của yêu cầu**; không đồng nhất số bước ít hơn với sản phẩm tốt hơn nếu phần mềm bỏ qua kiểm soát cần thiết.

### 10.1. Thang đánh giá một tiêu chí

| Điểm | Diễn giải |
| :---: | --- |
| **0** | Không đáp ứng; không có cách xử lý phù hợp được trình bày |
| **1** | Chỉ có workaround thủ công hoặc thay đổi lớn; rủi ro đáng kể |
| **2** | Có đường xử lý nhưng cần tùy biến/tích hợp đáng kể hoặc chưa chứng minh đầy đủ |
| **3** | Đạt cơ bản bằng sản phẩm/cấu hình được hỗ trợ; còn điều kiện hoặc hạn chế có thể kiểm soát |
| **4** | Đạt đầy đủ trong buổi demo với bằng chứng trực tiếp, quy trình/ngoại lệ/kiểm soát rõ ràng và vận hành hợp lý |

Không dùng điểm 0 cho **chưa trình diễn do thiếu thời gian** nếu nhà cung cấp chưa có cơ hội kiểm chứng; ghi trạng thái “chưa chứng minh”, quyết định có cho chạy bổ sung hay không, và chỉ quy đổi thành điểm theo quy chế đã công bố.

### 10.2. Trọng số ví dụ cho phần demo

| Nhóm tiêu chí | Trọng số minh họa |
| --- | ---: |
| Luồng nghiệp vụ đầu cuối | 30% |
| Xử lý ngoại lệ và kiểm soát nghiệp vụ | 25% |
| Chuyển dữ liệu và đối soát | 15% |
| Tích hợp, xử lý lỗi và khả năng truy vết | 15% |
| Phân quyền, SoD và kiểm toán | 10% |
| Khả năng sử dụng, báo cáo và vận hành | 5% |
| **Tổng** | **100%** |

Điểm quy đổi theo nhóm bằng **(điểm nhóm ÷ 4) × trọng số nhóm**. Ví dụ một giải pháp được lần lượt **4, 3, 2, 3, 3, 2** cho sáu nhóm trên:

**30 + 18,75 + 7,5 + 11,25 + 7,5 + 2,5 = 77,5/100 điểm demo**.

Đây chỉ là phép tính minh họa. Trọng số cần được chủ quy trình, CNTT và hội đồng lựa chọn thống nhất trước khi mời nhà cung cấp. Điểm nhóm có thể là trung bình có trọng số của các kịch bản con nhưng phải công khai công thức và xử lý trường hợp “chưa chứng minh”.

### 10.3. Tiêu chí bắt buộc không được bù bằng điểm trung bình

Một số tiêu chí có thể là **điều kiện bắt buộc (gate)**, chẳng hạn kiểm soát dữ liệu tài chính trọng yếu, phân quyền theo chính sách đã duyệt, khả năng đối soát, yêu cầu bảo mật/tuân thủ hoặc quy trình cốt lõi mà doanh nghiệp không thể bỏ. Nếu không chứng minh được một gate quan trọng, điểm demo cao ở phần giao diện không đủ để đề xuất lựa chọn ngay. Cần yêu cầu PoC, xem xét điều kiện khắc phục có thể kiểm chứng hoặc loại theo quy chế đánh giá.

Điều kiện loại trừ phải **được xác định trước**; không tự đặt tiêu chí mới sau khi đã thấy nhà cung cấp nào được lợi.

## 11. Bộ biểu mẫu dùng ngay

### 11.1. Phiếu ghi nhận một kịch bản

| Mục | Ví dụ ghi chép |
| --- | --- |
| ID / phiên bản script | DEMO-P2P-01 / v1.0 |
| Sản phẩm, phiên bản, môi trường | Tên sản phẩm, phiên bản công bố, sandbox đã được xác nhận |
| Người demo / người chấm | Người thao tác phía nhà cung cấp; owner nghiệp vụ và CNTT dự đánh giá |
| Dữ liệu đã dùng | Bộ mẫu DEMO-DATA-v1; mã PO-2609-017 |
| Bước đã quan sát | Nhận 120, QC từ chối 5, nhập hóa đơn 120, kiểm tra chặn thanh toán |
| Kết quả kỳ vọng | 115 được chấp nhận; 5 cần xử lý, giá trị chênh 6.250.000 đồng |
| Kết quả thực tế | Mô tả đúng điều nhìn thấy, kể cả thông báo và bút toán |
| Fit–gap / mức chứng minh | Fit chuẩn, fit cấu hình, cần tùy biến, chưa chứng minh... |
| Bằng chứng | Ảnh màn hình nếu được phép, mã log, đường dẫn biên bản, phiên bản cấu hình |
| Điểm, lý do, câu hỏi còn mở | Điểm 0–4 và căn cứ; người trả lời, hạn xử lý |

### 11.2. Danh sách câu hỏi theo sau demo

Những câu hỏi thường cần yêu cầu nhà cung cấp trả lời bằng tài liệu hoặc PoC:

- Chức năng vừa trình diễn là **chuẩn của sản phẩm**, **cấu hình**, **mã mở rộng** hay **tích hợp bên ngoài**?
- Có giới hạn phiên bản, số người dùng, số công ty, số giao dịch, giao diện hoặc vùng pháp lý không?
- Ai vận hành và sửa lỗi sau Go-live? Khi nâng cấp phiên bản, phần tùy biến hoặc kết nối bị ảnh hưởng thế nào?
- Hệ thống có API, event hoặc cơ chế nhập–xuất dữ liệu nào; cách chống gửi trùng, xử lý lỗi và đối soát ra sao?
- Nhật ký thay đổi và dữ liệu giao dịch có được truy xuất đầy đủ với vai trò kiểm toán không?
- Có bằng chứng của khách hàng tương đồng, tài liệu thiết kế tham khảo hoặc phương án thử tải/bảo mật phù hợp không?
- Phần gap tốn bao nhiêu công triển khai, bảo trì và kiểm thử hồi quy; ai chịu trách nhiệm và được ghi ở đâu trong hợp đồng?

### 11.3. Ma trận truy vết yêu cầu – demo – triển khai

| ID yêu cầu | Kịch bản chứng minh | Tình trạng sau demo | Rủi ro/giả định cần theo dõi | Bước tiếp theo |
| --- | --- | --- | --- | --- |
| REQ-P2P-07 | DEMO-P2P-01 | Fit cấu hình | Ngưỡng chênh lệch hóa đơn cần chủ quy trình phê duyệt | Kiểm chứng cấu hình trong fit–gap |
| REQ-O2C-05 | DEMO-O2C-01 | Fit chuẩn có điều kiện | Quy tắc tính hạn mức theo đơn chưa chốt | Chốt chính sách và đưa vào UAT |
| REQ-DATA-03 | DEMO-DATA-01 | Chưa chứng minh | Khả năng chạy lại và chống nạp trùng | Yêu cầu PoC và kế hoạch đối soát |
| REQ-INT-02 | DEMO-INT-01 | Gap cần tích hợp | Chi phí middleware, trực giám sát, xử lý lỗi | Đưa vào kiến trúc và TCO |

Các trạng thái trong bảng là **ví dụ cách ghi hồ sơ**, không phải kết luận về một sản phẩm ERP có thật. Sau khi chọn giải pháp, bảng truy vết giúp chuyển yêu cầu demo sang fit–gap chi tiết, backlog cấu hình/tùy biến, ca SIT/UAT, kế hoạch di chuyển dữ liệu và điều kiện nghiệm thu.

## 12. Các lỗi tổ chức demo thường làm sai lệch quyết định

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xem demo theo slide mẫu của từng nhà cung cấp | Không so được cùng một quy trình | Dùng script chung và buộc ánh xạ mọi phần demo về ID yêu cầu |
| Dùng dữ liệu quá sạch, một phòng ban, không có ngoại lệ | Không lộ điểm yếu tích hợp, dữ liệu và kiểm soát | Chọn ca thực tế đã xảy ra, thêm bước lỗi có chủ đích |
| Dùng dữ liệu sản xuất chưa được phép chia sẻ | Rò rỉ thông tin và tăng rủi ro bảo mật | Ẩn danh, tối thiểu hóa và kiểm soát môi trường demo |
| Không chốt kết quả kỳ vọng trước khi demo | Dễ chấm cảm tính, thay đổi chuẩn theo người trình diễn | Chủ quy trình ký tiêu chí trước buổi demo |
| Cho một tài khoản quản trị chạy mọi bước | Che giấu lỗ hổng phân quyền và quy trình duyệt | Dùng tài khoản đúng vai trò, có bước thử hành động trái quyền |
| Chỉ quan sát bước tạo chứng từ | Bỏ sót tác động đến kho, công nợ, sổ cái và báo cáo | Truy vết giao dịch từ đầu đến cuối, kiểm tra bút toán và trạng thái |
| Chấm ngang nhau cho tính năng có sẵn và lời hứa phát triển | Ước lượng sai nỗ lực, chi phí, rủi ro | Ghi mức chứng minh và phân loại fit–gap minh bạch |
| Không thể đặt lại trạng thái dữ liệu giữa các nhà cung cấp | Kết quả không so sánh được | Dùng bản dữ liệu đã đóng băng, chuẩn bị reset/clone sandbox |
| Không lưu câu hỏi và bằng chứng sau demo | Mất căn cứ lựa chọn và khó đưa vào thiết kế | PMO lập decision log và bảng truy vết yêu cầu |
| Lấy điểm demo làm quyết định lựa chọn duy nhất | Bỏ qua TCO, năng lực đối tác, bảo trì và hỗ trợ | Dùng điểm demo trong mô hình đánh giá tổng thể đã phê duyệt |

## 13. Bài tập áp dụng

Một doanh nghiệp phân phối đang lựa chọn ERP để thay hệ thống kho, bán hàng và kế toán. Doanh nghiệp có hiện tượng **hóa đơn nhà cung cấp đến trước kết quả QC**; **đơn bán vượt hạn mức tín dụng**; và **trùng khách hàng do hai hệ thống dùng mã khác nhau**. Nhóm lựa chọn có ba nhà cung cấp trong danh sách ngắn, mỗi nhà cung cấp có tối đa hai giờ trình diễn.

Hãy thiết kế một bộ demo có thể so sánh công bằng:

1. Chọn **ba kịch bản quan trọng nhất**, nêu ID, mục tiêu và lý do chọn.
2. Với mỗi kịch bản, xác định dữ liệu tối thiểu và **một ngoại lệ bắt buộc**.
3. Chỉ định vai trò cần thao tác và người chịu trách nhiệm chấm điểm.
4. Viết kết quả kỳ vọng để có thể kiểm tra bằng số liệu/trạng thái, không chỉ “hệ thống xử lý được”.
5. Chọn một **gate bắt buộc** và nêu điều kiện khiến phải kiểm chứng bổ sung trước khi đề xuất lựa chọn.
6. Đề xuất cách lưu kết quả để sau này truy vết sang fit–gap, SIT/UAT và kế hoạch di chuyển dữ liệu.

### Gợi ý tự đối chiếu

Một phương án hợp lý có thể chọn DEMO-P2P-01, DEMO-O2C-01 và DEMO-DATA-01: các ca này kiểm tra ba luồng rủi ro đã nêu. Với tình huống P2P, dùng số lượng và giá trị lệch rõ ràng, yêu cầu kho/QC/kế toán xử lý trong hệ thống. Với O2C, thử cùng một đơn qua nhân viên bán và người được ủy quyền tín dụng. Với dữ liệu khách hàng trùng, yêu cầu quy tắc đối chiếu khóa, quyết định gộp/tách và khả năng không mất liên kết hóa đơn. Điều kiện bắt buộc có thể là **không bỏ qua phê duyệt tín dụng** hoặc **không cho đối soát công nợ sai lệch thành trạng thái đã đạt**. Bộ chấm phải phân biệt điểm đã quan sát và những lời hứa cần PoC; mỗi tiêu chí có ID truy vết tới bước triển khai.

## 14. Checklist trước khi khóa kết quả demo

- [ ] Kịch bản xuất phát từ yêu cầu và ngoại lệ có owner nghiệp vụ xác nhận.
- [ ] Dữ liệu được phép chia sẻ, đã khử định danh và bảo toàn quan hệ chứng từ.
- [ ] Các nhà cung cấp nhận cùng yêu cầu, tiêu chí, trọng số và điều kiện thử.
- [ ] Có đủ tình huống thành công, bị chặn, sửa lỗi và hoàn tác theo chính sách.
- [ ] Người chấm đã kiểm tra liên kết nghiệp vụ–tồn kho–công nợ–kế toán–báo cáo.
- [ ] Có bước riêng cho phân quyền, log, di chuyển dữ liệu và lỗi tích hợp.
- [ ] Mỗi phát hiện có bằng chứng, phiên bản sản phẩm và mức độ chứng minh.
- [ ] Các gap được đánh giá chi phí, rủi ro, chủ sở hữu và kế hoạch kiểm chứng.
- [ ] Các tiêu chí bắt buộc không bị che lấp bởi điểm trung bình.
- [ ] Kết quả được ghi vào ma trận truy vết, có người phê duyệt và sẵn sàng bàn giao cho nhóm triển khai.

**Thông điệp cốt lõi:** demo ERP có chất lượng không nhằm chứng minh rằng nhà cung cấp thao tác được nhiều màn hình, mà nhằm kiểm chứng **doanh nghiệp có thể thực hiện và kiểm soát đúng nghiệp vụ của mình trên giải pháp ấy hay không**. Dữ liệu đại diện và ngoại lệ thực tế làm lộ ra các khoảng cách mà demo đẹp khó bộc lộ; tiêu chí trước, bằng chứng trực tiếp và bảng truy vết giúp biến buổi trình diễn thành cơ sở đáng tin cậy cho lựa chọn, triển khai và nghiệm thu ERP.
