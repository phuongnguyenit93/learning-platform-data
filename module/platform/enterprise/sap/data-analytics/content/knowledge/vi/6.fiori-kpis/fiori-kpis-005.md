# Thiết kế màn hình chi tiết đủ để giải thích biến động KPI

> **Trọng tâm bài học:** thiết kế màn hình chi tiết nối số KPI với đóng góp theo nhóm, dòng chứng từ và ngữ cảnh đủ để tái lập kết quả. **Nguyên tắc cốt lõi:** tổng, nhóm và dòng phải cùng định nghĩa, kỳ, đơn vị, phiên dữ liệu và phạm vi quyền; chứng minh được đóng góp số học chưa có nghĩa là đã xác minh nguyên nhân kinh doanh.

## Mục tiêu học tập

1. Viết hợp đồng ngữ cảnh từ ô KPI sang màn hình phân tích và ứng dụng chứng từ.
2. Chọn mức chi tiết dữ liệu, chiều phân tích và phép so sánh phù hợp với chỉ tiêu.
3. Thiết kế vùng tổng quan, vùng đóng góp và bảng chứng từ sao cho cộng khớp.
4. Phân biệt đóng góp số học, bất thường dữ liệu và nguyên nhân nghiệp vụ đã được xác minh.
5. Đặc tả hành vi khi thay bộ lọc, chọn nhóm, thiếu dữ liệu, chuyển ứng dụng hoặc thiếu quyền.
6. Tạo bộ kiểm thử có số kỳ vọng cho cả toàn bộ phạm vi và từng người dùng.

## 1. Bối cảnh và ranh giới của bài học

Một ô KPI báo **tăng 24%** mới chỉ cho biết có sự thay đổi. Người dùng còn phải xác định: đang so sánh những kỳ nào, nhóm nào đóng góp vào chênh lệch, chứng từ nào tạo nên các số đó và có đủ bằng chứng để hành động hay chưa. Màn hình chi tiết phải nối được chuỗi này mà không âm thầm thay đổi tiền tệ, phạm vi tổ chức, trạng thái chứng từ hoặc quyền xem dữ liệu.

Trong chương **KPI và Fiori** của module **SAP_DATA_ANALYTICS**, bài học tập trung vào thiết kế nội dung phân tích từ chứng từ SAP đến một màn hình có thể kiểm chứng. Không thay việc giải thích số liệu bằng một bộ biểu đồ đẹp; cũng không coi danh sách chứng từ là đủ nếu chưa đối chiếu được với KPI tổng.

**Điều kiện học:** biết khái niệm KPI, dimension, measure và chứng từ/dòng chứng từ. Có thể làm bài tập trên giấy hoặc bằng công cụ tính bảng. Các mã chỉ tiêu, nguồn và trường được đặt trong ví dụ là **tên logic của tình huống**, không phải lời khẳng định rằng một CDS view, API hay ứng dụng tiêu chuẩn với tên đó đã có sẵn.

## 2. Màn hình chi tiết cần trả lời điều gì?

### 2.1. Sáu câu hỏi bắt buộc

| Câu hỏi của người dùng | Bằng chứng phải xuất hiện trên màn hình |
|---|---|
| Con số này đang đo cái gì? | Tên nghiệp vụ, định nghĩa measure, đơn vị và trạng thái chứng từ được tính |
| Tăng/giảm so với cái gì? | Kỳ hiện tại, kỳ cơ sở, công thức chênh lệch, thời điểm dữ liệu |
| Thay đổi tập trung ở đâu? | Nhóm có số hiện tại, số cơ sở và đóng góp vào chênh lệch |
| Những chứng từ nào tạo nên nhóm đó? | Bảng chi tiết có khóa, số có dấu, ngày và liên kết liên quan |
| Có đang nhìn cùng một phạm vi không? | Bộ lọc hiệu lực, lựa chọn đang áp dụng, phạm vi quyền và quy tắc tiền tệ |
| Có thể tin và hành động đến mức nào? | Trạng thái tải dữ liệu, đối chiếu tổng, hạn chế và đường đi đến bằng chứng |

Một màn hình đạt yêu cầu khi người dùng khác có cùng quyền, cùng ngữ cảnh và cùng phiên dữ liệu có thể tái lập kết quả. Việc mở được biểu đồ hoặc bấm được liên kết chưa chứng minh điều này.

### 2.2. Đặt màn hình vào đúng cơ chế SAP

Trong nội dung SAP Smart Business, KPI gắn với các evaluation, tile và drill-down; drill-down cung cấp cách tương tác định trước với dữ liệu. Tài liệu SAP Learning cũng giới thiệu **Manage KPIs and Reports** trong bối cảnh SAP S/4HANA. Bài này dùng khái niệm đó để tách định nghĩa KPI khỏi cách trình bày chi tiết, không yêu cầu mọi landscape đều dùng cùng một ứng dụng cấu hình. [SAP Learning: Configuring Analytical Apps](https://learning.sap.com/courses/sap-fiori-system-administration-1/configuring-analytical-apps_f4b166a1-7fe6-48f6-a987-f54eccca21fd)

**Analytical List Page (ALP)** là lựa chọn đáng xem xét khi cần kết hợp biểu đồ, bảng và điều tra từng bước. Tài liệu SAPUI5 cho OData V4 mô tả KPI ở vùng đầu, bộ lọc và điều hướng từ nội dung; visual filter có giới hạn hỗ trợ. Đây là khả năng của framework trong tài liệu tương ứng, không bảo đảm một báo cáo đang có trong tenant đã cấu hình đủ. [SAPUI5: Analytical List Page](https://help.sap.com/docs/SAPUI5/7d0efeaa9ccd4731afb386284cfdc3a9/3d33684b08ca4490b26a844b6ce19b83.html)

Các lựa chọn cần quyết định trên hệ thống thực:

| Nhu cầu | Hướng xem xét | Điều không được mặc định |
|---|---|---|
| KPI đã được quản trị qua Smart Business | Report/drill-down tương ứng trong cấu hình hiện có | Tile đã trỏ đúng evaluation và nguồn chi tiết |
| Phân tích nhóm rồi làm việc với đối tượng nghiệp vụ | ALP nếu phiên bản và dịch vụ hỗ trợ | Mọi kiểu biểu đồ, bộ lọc hoặc tương tác đều có sẵn |
| Xem thuộc tính của một chứng từ cụ thể | Ứng dụng hiển thị đối tượng phù hợp | Truyền một số chứng từ là đủ để định danh duy nhất |
| Dữ liệu được mô hình hóa ở Datasphere, BW/4HANA hoặc trình bày qua SAC | Giữ cùng định nghĩa measure và hợp đồng ngữ cảnh xuyên các lớp | Tổng ở nền tảng dữ liệu tự nhiên khớp với CDS nguồn |

Trước khi triển khai, ghi rõ edition/release SAP S/4HANA, phiên bản SAPUI5, OData V2 hay V4, nguồn dịch vụ và kiểu report thực tế. Không trộn hướng dẫn cấu hình của các tổ hợp này thành một quy trình bấm nút chung.

## 3. Bắt đầu từ hợp đồng KPI, không bắt đầu từ biểu đồ

### 3.1. Mẫu hợp đồng nghiệp vụ

Hợp đồng phải đủ cụ thể để giải quyết tranh luận “tổng nào mới đúng”. Ví dụ dưới đây là dữ liệu giả lập của một doanh nghiệp, không phải cấu hình được SAP quy định.

| Thuộc tính | Quy ước trong tình huống |
|---|---|
| KPI logic | `BILL_NET_V1`: Giá trị thuần chứng từ lập hóa đơn |
| Ý nghĩa | Tổng giá trị trước thuế theo dòng lập hóa đơn thuộc phạm vi đã chọn |
| Số có dấu | Dòng hóa đơn dương; dòng ghi giảm và dòng hủy tương ứng âm theo quy tắc của bộ dữ liệu |
| Không bao gồm | Thuế; chứng từ nháp; dòng chưa hợp lệ; dữ liệu ngoài hai công ty được chọn |
| Không đồng nhất với | Doanh thu kế toán đã ghi nhận, tiền thu, lợi nhuận hoặc giá trị đơn hàng |
| Ngày quyết định kỳ | Ngày lập hóa đơn; không phải ngày nhập hệ thống hoặc ngày hạch toán |
| Kỳ cơ sở | 01/10/2026 đến 31/10/2026, gồm hai đầu ngày theo múi giờ nghiệp vụ UTC+07 |
| Kỳ hiện tại | 01/11/2026 đến 30/11/2026, cùng quy tắc ngày |
| Phiên dữ liệu | `R20261203-01`, hai kỳ được lấy từ cùng bộ dữ liệu đã chốt lúc 08:00 ngày 03/12/2026 UTC+07 |
| Tiền tệ | VND; dữ liệu tình huống không cần chuyển đổi ngoại tệ |
| Đơn vị hiển thị | Triệu VND; dữ liệu tính toán giữ nguyên VND |
| Mức chi tiết | Một dòng của một chứng từ lập hóa đơn trong một nguồn |
| Phạm vi tổ chức | Công ty A100 và B200, tiếp tục giới hạn theo quyền của người xem |
| Chiều giải thích đầu tiên | Khách hàng; công ty là chiều đối chiếu bổ sung |
| Tính chất so sánh | Hai kỳ hoạt động; không phải số dư đầu kỳ/các phát sinh/số dư cuối kỳ |

Đặc biệt, **ngày lập hóa đơn và ngày hạch toán không thay thế cho nhau**. Nếu kế toán đối chiếu với báo cáo sổ cái theo ngày hạch toán, phải thiết kế một bước đối chiếu có cầu nối nghiệp vụ riêng. Không đổi nhãn cột để làm hai báo cáo có vẻ khớp.

### 3.2. Khóa mức chi tiết trước khi bổ sung thông tin

Khóa logic của mỗi dòng trong ví dụ:

```text
(SourceId, BillingDocument, BillingDocumentItem)
```

`SourceId` phân biệt hệ thống/client nguồn theo quy ước của dự án. Số chứng từ hoặc số dòng riêng lẻ không đủ làm khóa. Công ty, khách hàng, ngày và giá trị là thuộc tính phân tích; khóa điều hướng của ứng dụng đích phải kiểm tra lại theo metadata của ứng dụng đó.

Ba phép kiểm tra trước khi dùng dữ liệu:

1. Không có hai bản ghi hợp lệ cùng khóa trong cùng phiên dữ liệu.
2. Quan hệ sang mô tả khách hàng, địa chỉ, ngôn ngữ hoặc phân loại không làm nhân dòng tiền.
3. Đọc cùng dòng sau khi bổ sung thuộc tính vẫn có cùng số tiền, tiền tệ và trạng thái nghiệp vụ.

**Ví dụ sai:** một chứng từ có hai dòng 250 và 150 triệu VND. Nếu đưa giá trị đầu chứng từ 400 vào cả hai dòng rồi cộng, màn hình thành 800. Một lỗi khác là mỗi dòng ghép được với hai bản mô tả khách hàng, làm tổng 400 thành 800 dù công thức cộng vẫn đúng cú pháp.

Không chữa lỗi bằng cách dùng `DISTINCT` cho mọi cột hoặc chỉ giữ một dòng bất kỳ. Phải sửa mức chi tiết và quan hệ ghép, sau đó đối chiếu lại từng khóa.

### 3.3. Khóa quy tắc cộng gộp

Với measure cộng được trong tình huống:

```text
K(C, P, U, R) = tổng SignedNetAmountVND của các dòng hợp lệ
               thỏa ngữ cảnh C, kỳ P, quyền người dùng U, phiên dữ liệu R

Current  = K(C, tháng 11, U, R)
Baseline = K(C, tháng 10, U, R)
Delta    = Current - Baseline
DeltaPct = Delta / Baseline × 100, khi Baseline > 0 trong hợp đồng này
```

Quy tắc hiển thị cho các trường hợp khác:

| Tình huống | Kết quả đúng theo hợp đồng mẫu |
|---|---|
| Cơ sở dương, hiện tại bằng 0 và đã xác nhận không có phát sinh | Chênh lệch âm; phần trăm tính bình thường |
| Cơ sở bằng 0, hiện tại dương | Hiển thị chênh lệch tuyệt đối và “Mới phát sinh”; không tạo phần trăm vô hạn |
| Cả hai bằng 0 với dữ liệu đầy đủ | Chênh lệch 0; phần trăm “Không áp dụng” theo quy ước này |
| Cơ sở âm | Không áp dụng công thức phần trăm của hợp đồng mẫu; cần quy tắc riêng được nghiệp vụ duyệt |
| Số tiền thiếu, lỗi tải hoặc phạm vi không được phép đọc | Không chuyển thành 0 và không tính chênh lệch như dữ liệu hoàn chỉnh |

Nếu dùng KPI tỷ lệ, không cộng các tỷ lệ con. Ví dụ độc lập: nhóm X có 9/10 giao dịch đúng hạn, Y có 1/90. Tỷ lệ chung là 10/100 = 10%, không phải trung bình của 90% và 1,11%. Tăng từ 8% lên 10% là **2 điểm phần trăm**, tương đương tăng tương đối 25%. Màn hình chi tiết cho KPI tỷ lệ phải cho phép kiểm tra cả tử số và mẫu số; không tái sử dụng nguyên công thức đóng góp theo số tiền.

## 4. Ví dụ hoàn chỉnh: từ 13 dòng chứng từ đến màn hình giải thích +24%

Tất cả mã, thời điểm và giá trị dưới đây đều **giả lập để học**. Dấu chấm trong số tổng hợp là dấu phân cách hàng nghìn; dấu phẩy là dấu thập phân. Trong hai bảng dòng, số tiền được ghi bằng **triệu VND** để dễ tự tính. Không có dòng bị thiếu hoặc lỗi tiền tệ trong bộ dữ liệu này.

Nguồn tất cả các dòng là `S4P-100`; ngày đều thuộc năm 2026; công ty A100 có khách hàng A, B và công ty B200 có khách hàng C, D. Các dòng được chấp nhận theo quy tắc của tình huống. Dòng gốc đã bị hủy vẫn được giữ cùng dòng hủy âm để tái lập tổng, không vừa loại dòng gốc vừa cộng thêm dòng hủy âm.

### 4.1. Kỳ cơ sở: tháng 10

| Công ty | Khách hàng | Chứng từ | Dòng | Ngày lập hóa đơn | Giá trị có dấu | Loại nghiệp vụ |
|---|---|---|---|---|---:|---|
| A100 | A | O101001 | 10 | 08/10 | 250 | Hóa đơn |
| A100 | A | O101001 | 20 | 08/10 | 150 | Hóa đơn |
| A100 | B | O102001 | 10 | 14/10 | 350 | Hóa đơn |
| B200 | C | O103001 | 10 | 20/10 | 250 | Hóa đơn |

Kỳ cơ sở có **4 dòng, 3 chứng từ phân biệt**, tổng 1.000 triệu VND. Hai dòng O101001 khác nhau về khóa, không phải bản ghi trùng.

### 4.2. Kỳ hiện tại: tháng 11

| Công ty | Khách hàng | Chứng từ | Dòng | Ngày lập hóa đơn | Giá trị có dấu | Loại nghiệp vụ / tham chiếu |
|---|---|---|---|---|---:|---|
| A100 | A | N201001 | 10 | 05/11 | 500 | Hóa đơn |
| A100 | A | N201002 | 10 | 18/11 | 200 | Hóa đơn |
| A100 | B | N202001 | 10 | 09/11 | 300 | Hóa đơn |
| A100 | B | N202002 | 10 | 23/11 | -40 | Ghi giảm, tham chiếu N202001/10 |
| B200 | C | N203001 | 10 | 12/11 | 220 | Hóa đơn |
| B200 | C | N203002 | 10 | 24/11 | -40 | Ghi giảm, tham chiếu N203001/10 |
| B200 | D | N204001 | 10 | 16/11 | 100 | Hóa đơn |
| B200 | D | N204002 | 10 | 25/11 | 60 | Hóa đơn sau đó bị hủy |
| B200 | D | N204003 | 10 | 27/11 | -60 | Hủy, tham chiếu N204002/10 |

Kỳ hiện tại có **9 dòng, 9 chứng từ phân biệt**. Tổng phần dương là 1.380, tổng phần âm là -140, tổng ròng là **1.240 triệu VND**. Nếu người dùng muốn xem “chỉ dòng âm”, phải chỉ rõ đây là một lát cắt giải thích, không đổi tên tổng -140 thành KPI tháng 11 đầy đủ.

### 4.3. Bảng đóng góp theo khách hàng

Đối với nhóm không xuất hiện trong một kỳ, chỉ dùng 0 khi đã xác nhận kỳ đó đầy đủ và nhóm không có dòng thuộc phạm vi. Không áp dụng quy tắc này cho giá trị bị null hay lỗi truy vấn.

| Khách hàng | Tháng 10 | Tháng 11 | Chênh lệch | Thay đổi so với chính kỳ cơ sở của nhóm |
|---|---:|---:|---:|---|
| A | 400 | 700 | +300 | +75% |
| B | 350 | 260 | -90 | -25,71% |
| C | 250 | 180 | -70 | -28% |
| D | 0 | 100 | +100 | Mới phát sinh |
| **Tổng** | **1.000** | **1.240** | **+240** | **+24%** |

Đẳng thức phải giữ:

```text
700 + 260 + 180 + 100 = 1.240
400 + 350 + 250 +   0 = 1.000
300 -  90 -  70 + 100 =   240
1.000 + 240 = 1.240
```

A có đóng góp +300, lớn hơn chênh lệch tổng +240 vì B và C bù trừ -160, còn D đóng góp +100. Nếu hiển thị “tỷ trọng đóng góp vào chênh lệch ròng”, A là 125%, không phải lỗi tính toán. Cần giải thích mẫu số và cho phép số âm; không ép mọi tỷ trọng về 0–100%.

Để tránh gây nhầm, thiết kế mặc định trong bài ưu tiên **chênh lệch tuyệt đối**. Nếu cần tỷ trọng theo độ lớn thay đổi, mẫu số khác là `|300| + |-90| + |-70| + |100| = 560`; tỷ trọng của A khi đó là 53,57%. Không đặt hai tỷ trọng này cạnh nhau dưới cùng một nhãn “% đóng góp”.

### 4.4. Đóng góp không tự động là nguyên nhân

Từ dữ liệu trên có thể kết luận:

> Khách hàng A đóng góp +300 triệu VND vào chênh lệch +240 triệu VND giữa hai tháng; ở tháng 11, hai dòng N201001/10 và N201002/10 cộng thành 700 triệu VND.

Chưa đủ dữ liệu để kết luận:

> A tăng do chương trình bán hàng thành công hoặc do giá bán tăng.

Muốn phân tích giá, lượng, cơ cấu hay điều chỉnh kỳ phải có trường và phương pháp phân rã tương ứng. Việc tìm được chứng từ lớn nhất chỉ giải thích **cấu thành** số liệu, không chứng minh quan hệ nhân quả. Trên giao diện nên tách “Đóng góp số học” với “Nhận định nghiệp vụ”, kèm người xác minh và bằng chứng nếu có.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định thiết kế | Lý do và điều kiện kiểm chứng |
|---|---|
| Giữ KPI toàn phạm vi, hiện tổng nhóm đang chọn ở vùng riêng | Tránh nhầm 700 của A thành 1.240 của hai công ty; mỗi tổng luôn có nhãn phạm vi |
| Dùng chênh lệch tuyệt đối làm trục giải thích chính | Cộng được +300 − 90 − 70 + 100 = +240; không khiến người xem cộng các tỷ lệ có mẫu số khác nhau |
| Lấy hợp tập khách hàng hai kỳ, giữ cặp gốc/hủy theo hợp đồng | D mới phát sinh không biến mất; +60/−60 không mất dấu vết dù ảnh hưởng ròng bằng 0 |
| Gắn phiên dữ liệu và quyền với mọi truy vấn | Không đối chiếu tổng cũ với dòng mới hay tổng U-ALL với bảng U-A; sai ngữ cảnh phải được phát hiện trước khi kết luận sai số |

### 4.6. Hồ sơ đầu ra đầu-cuối để bàn giao

**Đầu vào cố định:** hợp đồng `BILL_NET_V1` ở mục 3, 13 dòng ở mục 4.1–4.2, người dùng U-ALL được đọc A100+B200, phiên `R20261203-01`, VND và ngày lập hóa đơn. **Sản phẩm bàn giao** là đặc tả màn hình bốn vùng ở mục 5.4 cùng các tiêu chí dưới đây; không phải một ứng dụng SAP đã triển khai.

| Given — điều kiện | When — thao tác | Then — đầu ra có thể đối chiếu |
|---|---|---|
| Ngữ cảnh đầu vào cố định, chưa chọn khách hàng | Mở từ tile sang chi tiết | Hiện tháng 10 là 1.000, tháng 11 là 1.240 triệu VND, +240 và +24%; vùng ngữ cảnh giữ đủ kỳ, công ty và phiên |
| Toàn phạm vi đã tải đủ | Mở bảng đóng góp | A: 400→700, B: 350→260, C: 250→180, D: 0→100; tổng chênh lệch +240 |
| Đang xem bốn nhóm | Chọn A rồi chuyển tab kỳ | Tổng KPI vẫn 1.240; vùng A ghi 400→700, +300, +75%; bảng hiện đúng hai dòng của mỗi kỳ |
| Đã chọn dòng N201002/10 trong A | Mở chứng từ rồi quay lại | Dịch vụ đích kiểm tra khóa/quyền; khi trở lại vẫn giữ A, tab kỳ và phiên theo đặc tả; nếu làm mới thì công bố phiên mới và tính lại đồng bộ |
| Ngoại lệ: chọn D, kỳ cơ sở đầy đủ nhưng không có dòng D | Xem so sánh và bảng tháng 11 | Cơ sở 0, hiện tại 100, +100, nhãn “Mới phát sinh”; hiện +100/+60/−60, không chia cho 0 và không xóa cặp hủy |
| Ngoại lệ: truy vấn dòng thất bại trong khi tổng đã đọc được | Mở bảng chứng từ | Giữ trạng thái thật của tổng, báo phần chi tiết chưa khả dụng; không đổi lỗi thành 0 và không ghi “Đã đối chiếu” |

Kết luận mẫu: “Đã kiểm chứng phép cộng của bộ dữ liệu và thiết kế đường truy vết; chưa xác minh cấu hình/runtime SAP hoặc nguyên nhân giá/lượng.” Khi triển khai, lưu kết quả quan sát và bằng chứng của từng phép thử; không biến tiêu chí kỳ vọng thành xác nhận PASS chưa thực thi.

## 5. Kiến trúc thông tin: bốn lớp bằng chứng

```mermaid
flowchart TD
    A["Ô KPI và ngữ cảnh ban đầu"] --> B["Tổng hiện tại - cơ sở - chênh lệch"]
    B --> C["Phân rã theo khách hàng hoặc công ty"]
    C --> D["Dòng chứng từ tạo nên nhóm và kỳ đã chọn"]
    D --> E["Ứng dụng hiển thị chứng từ được phép truy cập"]
    B --> F["Định nghĩa - phiên dữ liệu - trạng thái đối chiếu"]
    C --> F
    D --> F
```

Các mũi tên là thiết kế luồng thông tin, không phải khẳng định một nút điều hướng hay tương tác đã được tạo tự động.

### 5.1. Vùng đầu trang: giữ câu hỏi ban đầu trong tầm mắt

Nên giữ lại, kể cả khi vùng bộ lọc thu gọn:

- Tên KPI và đơn vị; nhãn “Tháng 11 so với tháng 10/2026”.
- Hiện tại 1.240; cơ sở 1.000; chênh lệch +240; thay đổi +24%.
- Công ty hiệu lực, ngày dùng phân kỳ, tiền tệ và phiên dữ liệu.
- Trạng thái dữ liệu: “Hai kỳ đầy đủ; chốt 03/12/2026 08:00 UTC+07”.
- Đường mở định nghĩa và quy tắc loại trừ.

Không tự gán màu xanh cho số tăng. Với một KPI chi phí, công nợ quá hạn hoặc sai lệch đối chiếu, tăng có thể xấu. Với KPI trong bài, nếu chưa duyệt mục tiêu và ngưỡng đánh giá thì hiển thị thay đổi trung tính, không suy ra “đạt” chỉ từ dấu dương.

### 5.2. Vùng đóng góp: chọn chiều theo câu hỏi

| Chiều / cách nhìn | Câu hỏi được giải quyết | Cảnh báo khi đọc |
|---|---|---|
| Khách hàng với hai kỳ và chênh lệch | Nhóm nào đóng góp vào biến động? | Khách hàng mới phải hiện cả khi không có dòng tháng 10 |
| Công ty | Biến động nằm ở phạm vi pháp nhân nào? | Tổng chỉ gồm công ty được phép xem |
| Dòng âm và liên kết điều chỉnh | Có khoản ghi giảm/hủy lớn không? | Không loại dòng gốc rồi trừ lần nữa |
| Ngày trong từng kỳ | Biến động có tập trung vào một số ngày? | So sánh kỳ đủ ngày với kỳ chưa đủ ngày có thể gây ngộ nhận |
| Danh sách có độ lớn chênh lệch giảm dần | Điều gì nên kiểm tra trước? | Phải giữ các nhóm giảm, không chỉ xếp theo giá trị hiện tại |

Biểu đồ thanh phân kỳ hoặc biểu đồ chênh lệch theo nhóm thường dễ so sánh dấu và độ lớn hơn một biểu đồ tròn. Nếu dùng waterfall, nhãn phải nói rõ đây là cầu nối **số kỳ cơ sở + chênh lệch theo nhóm = số kỳ hiện tại**. Nó không phải chuỗi phát sinh số dư theo thời gian.

Nếu chỉ hiện hai nhóm có độ lớn chênh lệch lớn nhất, A và D có tổng chênh lệch +400. Nhóm **Còn lại** phải là -160 để cầu nối vẫn ra +240. Nhãn cần ghi rõ Top 2 theo `abs(chênh lệch)`; không giả vờ đây là toàn bộ tập khách hàng.

### 5.3. Bảng dòng: đủ để kiểm tra, không nhồi mọi trường

| Nhóm cột | Cột tối thiểu và mục đích |
|---|---|
| Định danh | Nguồn, số chứng từ, số dòng; giữ mã dưới dạng chuỗi để không mất số 0 đầu |
| Phân kỳ | Ngày lập hóa đơn, nhãn kỳ; ngày nhập/ngày hạch toán có thể thêm để điều tra nhưng không đổi nghĩa bộ lọc |
| Phạm vi | Công ty, khách hàng và các chiều đang được dùng để phân rã |
| Giá trị | Giá trị có dấu, VND, thang hiển thị; nếu có ngoại tệ phải thêm số gốc và quy tắc chuyển đổi |
| Giải thích ngoại lệ | Loại dòng, trạng thái, chứng từ tham chiếu, lý do nếu dữ liệu nguồn có |
| Hành động | Xem chứng từ; chỉ hiện/cho phép trong phạm vi quyền và khả năng điều hướng đã xác minh |

Bảng phải có tổng của **toàn bộ kết quả đã lọc**, không dùng tổng của trang đang tải làm tổng nghiệp vụ. Nếu có phân trang, ghi “9 dòng kết quả; đang hiển thị 5 dòng”, không ghi “Tổng 5”. Đếm dòng và đếm chứng từ phân biệt là hai chỉ tiêu khác nhau.

### 5.4. Bản đặc tả màn hình mẫu

```text
GIÁ TRỊ THUẦN CHỨNG TỪ LẬP HÓA ĐƠN
Phạm vi KPI: A100 + B200 | VND | ngày lập hóa đơn | R20261203-01
Tháng 11/2026: 1.240 triệu     Tháng 10/2026: 1.000 triệu
Chênh lệch: +240 triệu        Thay đổi: +24%
Dữ liệu hai kỳ đầy đủ, chốt 03/12/2026 08:00 UTC+07
[Định nghĩa và loại trừ] [Thông tin đối chiếu]

BỘ LỌC HIỆU LỰC
Kỳ hiện tại: 01–30/11 | Kỳ cơ sở: 01–31/10
Công ty: A100, B200 | Đơn vị: triệu VND
[Áp dụng] [Khôi phục ngữ cảnh từ KPI]

ĐÓNG GÓP THEO KHÁCH HÀNG
A +300 | D +100 | B -90 | C -70
[Biểu đồ] [Bảng đối chiếu hai kỳ]
Lựa chọn phân tích: Khách hàng A [Xóa lựa chọn]

PHẠM VI ĐANG CHỌN: A
Hiện tại: 700 | Cơ sở: 400 | Chênh lệch: +300 | +75%
Bảng dòng: [Tháng 11] [Tháng 10]
Tháng 11: N201001/10 +500; N201002/10 +200; tổng 700
Tháng 10: O101001/10 +250; O101001/20 +150; tổng 400
[ Xem chứng từ của dòng được chọn ]

KIỂM CHỨNG
Tổng nhóm = KPI: Khớp | Tổng dòng của nhóm = Tổng nhóm: Khớp
Nguồn chứng từ và phiên dữ liệu: xem chi tiết
```

Đây là wireframe logic, không phải tên nút tiêu chuẩn cần tìm nguyên văn trong SAP. Phân biệt rõ hai tổng:

- **Phạm vi KPI** vẫn là A100 + B200 với hiện tại 1.240.
- **Phạm vi đang chọn** là A với hiện tại 700.

Có thể thiết kế để việc chọn A đổi luôn KPI đầu trang, nhưng khi đó phải đổi nhãn và bộ lọc hiệu lực cùng lúc. Không được để đầu trang vẫn mang nhãn “Toàn bộ” trong khi giá trị đã thành 700.

## 6. Hợp đồng ngữ cảnh giữa các màn hình

### 6.1. Những gì phải giữ và những gì được phép đổi

Một “ngữ cảnh” không chỉ là vài ô lọc thấy trên trang. Nó còn chứa những lựa chọn mặc định, tham số bắt buộc và quy tắc không được người dùng tùy ý bỏ qua.

| Thành phần | Khi từ tile sang phân tích | Khi từ nhóm sang bảng dòng | Khi sang ứng dụng chứng từ |
|---|---|---|---|
| Định nghĩa KPI / phiên bản | Giữ đúng evaluation và measure | Giữ | Đặt làm thông tin đối chiếu nếu đích không xử lý KPI |
| Kỳ hiện tại, kỳ cơ sở, loại ngày | Truyền và hiện rõ | Chọn kỳ bảng đang xem; không mất kỳ còn lại | Chứng từ phải thuộc kết quả đã chọn; đích có thể dùng trường ngày khác |
| Công ty và các bộ lọc bắt buộc | Giữ, sau đó áp quyền | Chỉ được thu hẹp trong phạm vi quyền | Truyền trường ánh xạ cần thiết; đích kiểm tra quyền lại |
| Tiền tệ, quy tắc chuyển đổi | Không được rơi về mặc định khác | Giữ cho tổng đối chiếu | Nếu đích hiển thị tiền tệ khác, nêu rõ khác biệt |
| Khách hàng đang chọn | Chưa có hoặc từ điều hướng vào | Áp dụng và hiện nhãn lựa chọn | Không thay thế khóa chứng từ |
| Phiên dữ liệu / thời điểm chốt | Giữ nếu thiết kế hỗ trợ | Giữ | Đích live có thể khác; phải cảnh báo nếu không đọc cùng phiên |
| Quyền người dùng | Máy chủ thực thi | Máy chủ thực thi | Ứng dụng/dịch vụ đích tự thực thi |

Ví dụ hợp đồng logic, **không phải payload chuẩn của một API SAP**:

```json
{
  "indicator": "BILL_NET_V1",
  "measure": "SignedNetAmountVND",
  "currentPeriod": {"from": "2026-11-01", "to": "2026-11-30"},
  "baselinePeriod": {"from": "2026-10-01", "to": "2026-10-31"},
  "periodDateRole": "BillingDate",
  "businessTimeZone": "UTC+07:00",
  "companyScopeRequested": ["A100", "B200"],
  "displayCurrency": "VND",
  "displayScale": 1000000,
  "datasetVersion": "R20261203-01",
  "selectedCustomer": null,
  "selectedDetailPeriod": "CURRENT"
}
```

Danh sách công ty trong payload là **yêu cầu lọc**, không phải bằng chứng được cấp quyền. Không đưa danh sách toàn bộ quyền hoặc thông tin nhạy cảm vào URL chỉ để tiện giữ trạng thái. Máy chủ xác định phạm vi được phép và xử lý yêu cầu không hợp lệ.

### 6.2. Không tin mặc định của ứng dụng đích

SAPUI5 mô tả rằng điều hướng vào ứng dụng Fiori elements có filter bar sẽ xử lý ngữ cảnh vào và điền bộ lọc; cách xử lý có quy tắc đối với target mapping, giá trị mặc định và tiền tệ. Vì vậy phải kiểm tra kết quả sau điều hướng, không chỉ kiểm tra nguồn đã gửi tham số. [SAPUI5: Navigation to an App (Inbound Navigation)](https://help.sap.com/docs/SAPUI5/3f47ec0c79a547aeaa23090b74c9520c/c337d8bde8c544598969c8e4edaab262.html)

Ví dụ lỗi cần chủ động thử:

- Tile gửi A100 nhưng variant người dùng ở đích từng lưu B200.
- Nguồn dùng `BillingDate`, đích chỉ có bộ lọc theo `PostingDate`.
- Nguồn không gửi tiền tệ và đích dùng mặc định khác của người dùng.
- Bộ lọc khách hàng được ánh xạ sang một trường có tên giống nhưng khác ý nghĩa.
- URL chỉ có số chứng từ, trong khi nguồn/client hoặc khóa bổ sung mới xác định được đúng đối tượng.

Không ánh xạ ngày theo tên gần giống rồi coi là đúng. Nếu đích không hỗ trợ cùng phép lọc, phải công bố khác biệt, yêu cầu người dùng xác nhận một phạm vi mới hoặc chọn một đích khác phù hợp.

### 6.3. Điều hướng và quay lại

Trong Fiori elements cho OData V4, điều hướng giữa ứng dụng cần cấu hình đích và outbound navigation; semantic object/action và mapping là các khái niệm liên quan. Đủ khóa đối tượng có thể cho phép đi vào trang đối tượng thay vì một danh sách. Bài học không ấn định semantic object hoặc tên thuộc tính cho chứng từ lập hóa đơn của hệ thống người học. [SAP Learning: Configuring External Navigation](https://learning.sap.com/courses/developing-an-sap-fiori-elements-app-based-on-a-cap-odata-v4-service/configuring-external-navigation_dd4d7f6f-7857-4604-b993-70012c702c3f)

Đặc tả đích cần có:

1. Đối tượng nghiệp vụ và chế độ xem, không mặc định mở chế độ sửa.
2. Khóa cần truyền, ánh xạ nguồn–đích và giá trị kỳ vọng cho từng dòng kiểm thử.
3. Phản ứng khi không có đích, có nhiều đích hoặc người dùng không đủ quyền.
4. Hành vi quay lại: bộ lọc, nhóm đã chọn, tab kỳ và vị trí bảng được phục hồi đến mức nào.
5. Quy tắc khi chứng từ live đã thay đổi so với phiên dữ liệu phân tích.

Nếu phiên dữ liệu của báo cáo được cố định nhưng ứng dụng chứng từ đọc live, người dùng có thể thấy trạng thái mới. Hiển thị hai thời điểm riêng; không nói “số liệu hoàn toàn đồng nhất” nếu chưa đối chiếu. Nếu hệ thống không hỗ trợ phục hồi phiên dữ liệu cũ, lúc quay lại cần nêu rằng báo cáo đã được làm mới và tính lại cả hai kỳ, không trộn tổng cũ với dòng mới.

## 7. Từ dữ liệu đến màn hình: quy tắc triển khai logic

### 7.1. Một mô hình số liệu, nhiều cách nhìn

Nguyên tắc thiết kế là tổng KPI, tổng nhóm và tổng dòng dựa trên cùng hợp đồng. Có thể dùng các query khác nhau cho hiệu năng, nhưng các query phải chứng minh được cùng ngữ nghĩa.

Luồng xử lý logic:

```text
Nhận ngữ cảnh và kiểm tra tham số
→ xác định quyền ở phía máy chủ
→ đọc đúng phiên dữ liệu / công bố thời điểm thực tế
→ áp cùng bộ lọc nghiệp vụ cho cả hai kỳ
→ giữ đúng mức chi tiết và số có dấu
→ tính tổng từng kỳ
→ tổng hợp theo chiều bằng hợp của nhóm từ hai kỳ
→ tính chênh lệch rồi sắp xếp theo tiêu chí đã công bố
→ truy vấn dòng chi tiết cho nhóm/kỳ được chọn
→ đối chiếu tổng trước khi gắn nhãn kết quả đầy đủ
```

**Hợp của nhóm từ hai kỳ** rất quan trọng. Nếu chỉ lấy nhóm có trong kỳ cơ sở rồi ghép sang hiện tại, khách hàng D sẽ biến mất. Nếu chỉ lấy nhóm có hiện tại, một khách hàng ngừng phát sinh có thể biến mất. Dùng tập khóa hợp hoặc giải pháp tương đương; sau đó mới gán 0 cho nhóm thực sự không có dòng trong kỳ đã xác nhận đầy đủ.

### 7.2. Những bất biến có thể kiểm tra

Với cùng `C`, `U`, `R` và measure cộng được:

```text
Tổng KPI kỳ hiện tại = tổng tất cả nhóm kỳ hiện tại
Tổng KPI kỳ cơ sở    = tổng tất cả nhóm kỳ cơ sở
Chênh lệch tổng      = tổng chênh lệch nhóm
Tổng nhóm trong kỳ  = tổng dòng đầy đủ của nhóm trong kỳ
Tổng xuất dữ liệu   = tổng của cùng phạm vi và cùng phiên dữ liệu được yêu cầu
```

Các đẳng thức áp dụng cho **toàn bộ nhóm hợp lệ**, không chỉ các dòng/nhóm đang nhìn thấy sau Top N hoặc phân trang. Khi mỗi nhóm chồng lấp nhau, chẳng hạn một chứng từ được gắn nhiều nhãn, không được giả định tổng các nhãn bằng KPI nếu chưa có quy tắc phân bổ.

### 7.3. Làm tròn và chuyển đổi tiền tệ

Tính bằng số tiền chưa làm tròn; chỉ làm tròn ở lớp trình bày. Ví dụ 1.240 triệu VND tương ứng 1.240.000.000 VND trong dữ liệu. Không cộng các giá trị tile đã làm tròn để tái lập tổng chi tiết.

Nếu nguồn có nhiều tiền tệ, hợp đồng phải bổ sung:

- Số tiền gốc và mã tiền tệ của từng dòng.
- Tiền tệ báo cáo, loại tỷ giá, ngày tỷ giá và quy tắc chuyển đổi.
- Chuyển đổi trước hay sau cộng gộp theo thiết kế của measure.
- Xử lý thiếu tỷ giá và khả năng phân biệt biến động kinh doanh với biến động do tỷ giá.

Một tổng 100 USD + 100 EUR không được ghi là 200 “tiền”. Không chữa thiếu tỷ giá bằng cách gán tỷ giá 1 hoặc bỏ dòng nhưng vẫn báo “Đã đối chiếu”. Bộ dữ liệu thực hành chỉ có VND để cô lập vấn đề thiết kế màn hình.

### 7.4. Độ mới và tính đầy đủ là hai điều khác nhau

“Lần truy vấn gần nhất 09:00” không chứng minh chứng từ nguồn đã được nạp đến 09:00. Nếu đi qua CDS, luồng trích xuất và một mô hình ở Datasphere/BW/4HANA, nên phân biệt:

| Mốc thông tin | Ý nghĩa |
|---|---|
| Thời điểm đọc giao diện | Người dùng vừa yêu cầu số lúc nào |
| Mốc hoàn tất xử lý dữ liệu | Bộ dữ liệu phân tích hoàn thành xử lý đến đâu |
| Mốc dữ liệu nguồn bao phủ | Những chứng từ/ngày nghiệp vụ nào đã được bao gồm |
| Phiên định nghĩa measure | Công thức và loại trừ nào được dùng |

Đây là yêu cầu thông tin của thiết kế, không phải khẳng định mọi sản phẩm SAP tự cung cấp đủ bốn mốc. Khi chưa có bằng chứng đầy đủ, ghi “Chưa xác nhận hoàn tất kỳ” thay vì dùng nhãn “Real time” chung chung.

## 8. Tương tác phải có quy tắc rõ ràng

| Thao tác | Hành vi cần đặc tả | Bằng chứng nghiệm thu |
|---|---|---|
| Chọn khách hàng A trên biểu đồ/bảng nhóm | Áp lựa chọn vào phần chi tiết; hiện nhãn A | Hai dòng tháng 11 tổng 700; hai dòng tháng 10 tổng 400 |
| Xóa lựa chọn | Trở về tập khách hàng đầy đủ trong phạm vi quyền | Hiện tại 1.240; cơ sở 1.000 nếu được phép xem cả hai công ty |
| Đổi chiều sang công ty | Xóa hoặc duy trì lựa chọn khách hàng theo quy tắc công khai | Không có bộ lọc ẩn khiến người dùng tưởng đang xem toàn công ty |
| Chuyển tab kỳ | Chỉ thay tập dòng của bảng, giữ nhãn kỳ rõ ràng | Tháng 10 có 4 dòng, tháng 11 có 9 dòng ở toàn phạm vi |
| Chọn “chỉ dòng âm” | Hiện đây là lát cắt bổ sung | Tháng 11 tổng -140, không thay KPI đầy đủ một cách âm thầm |
| Thay công ty rồi áp dụng | Tính lại hai kỳ và chênh lệch cùng nhau | Không giữ chênh lệch tổng cũ với dòng mới |
| Làm mới dữ liệu | Chuyển đồng bộ sang phiên mới hoặc báo chưa hoàn tất | Tổng, nhóm, dòng có cùng phiên; không trộn cache khác phiên |
| Xuất dữ liệu | Nêu rõ kỳ, lựa chọn, quyền, toàn bộ kết quả hay trang hiện tại | Đối chiếu được tổng và số dòng đúng phạm vi xuất |
| Lưu variant | Lưu tùy chọn trình bày/bộ lọc được phép | Không biến variant thành cách vượt quyền hoặc xóa ràng buộc nghiệp vụ |

Không đặt một bộ lọc cùng ý nghĩa ở nhiều nơi nhưng cho hành vi khác nhau. SAP Fiori Design Guidelines mô tả filter bar là nơi đặt tiêu chí giới hạn dữ liệu được tải và hiển thị. Thiết kế này dùng một vùng bộ lọc hiệu lực, còn lựa chọn trong biểu đồ được hiển thị riêng để người dùng hiểu vì sao bảng đang thu hẹp. [SAP Fiori Design: Filter Bar](https://www.sap.com/design-system/fiori-design-web/v1-139/ui-elements/filter-bar)

Không khẳng định việc bấm thanh sẽ tự lọc bảng trong mọi ALP. Cần kiểm tra cấu hình liên kết chart–table ở đúng framework và mô tả chính xác hành vi thực tế. Nếu không có tương tác trực tiếp, cung cấp một thao tác rõ như “Xem dòng của nhóm” thay vì làm người dùng đoán.

## 9. Quyền truy cập là một phần của ý nghĩa KPI

### 9.1. Số kỳ vọng theo phạm vi quyền

Trong tình huống, giả sử hệ thống đã cấu hình và kiểm chứng được các phạm vi sau. Đây là ma trận kiểm thử, không phải mẫu tên role SAP bắt buộc.

| Người dùng thử | Công ty được phép | Tháng 10 | Tháng 11 | Chênh lệch | Tỷ lệ thay đổi |
|---|---|---:|---:|---:|---:|
| U-ALL | A100 và B200 | 1.000 | 1.240 | +240 | +24% |
| U-A | Chỉ A100 | 750 | 960 | +210 | +28% |
| U-B | Chỉ B200 | 250 | 280 | +30 | +12% |
| U-NONE | Không được đọc phạm vi bài toán | Không trả số | Không trả số | Không tính | Không tính |

U-A phải thấy các nhóm A, B; U-B thấy C, D. Cả hai kỳ phải chịu cùng chính sách quyền, trừ khi có một yêu cầu lịch sử quyền riêng được phê duyệt. Thay đổi quyền giữa hai lần mở trang có thể làm thay đổi tổng; đó không phải biến động kinh doanh cần gộp vào chênh lệch tháng.

### 9.2. Kiểm thử ngoài giao diện

- Gửi lại yêu cầu với B200 bằng tài khoản U-A: máy chủ vẫn ngăn dữ liệu ngoài phạm vi.
- Mở liên kết chứng từ của B200 bằng U-A: dịch vụ/ứng dụng đích phải kiểm tra quyền, không chỉ ẩn nút ở nguồn.
- Kiểm tra export, drill-down, tìm kiếm và các endpoint liên quan, không chỉ tile.
- Đảm bảo cache được phân tách theo ngữ cảnh quyền; không dùng kết quả U-ALL cho U-A.
- Không hiển thị tổng toàn doanh nghiệp và số “còn lại bị ẩn” cho người chỉ được phép xem A100, vì có thể suy ra giá trị B200.

Một tổ chức có thể phê duyệt chính sách xem tổng nhưng không xem chi tiết. Nếu có, phải thiết kế mô hình công bố tổng và quyền riêng, ghi rõ mức giải thích bị giới hạn. Không tự thêm ngoại lệ này để chữa lỗi bảng chi tiết trống.

Với U-NONE, thông báo không được tiết lộ số dòng, khách hàng hoặc tổng ngoài quyền. Hệ thống có thể ghi nguyên nhân chi tiết vào log cho người quản trị có thẩm quyền; thông báo người dùng chỉ cần cho biết không thể truy cập phạm vi yêu cầu. Không hiển thị KPI bằng 0 như thể đã đọc xong dữ liệu.

## 10. Các trạng thái khó cần thiết kế trước

| Trạng thái | Hiển thị và xử lý nên có | Cách xử lý sai |
|---|---|---|
| Không có phát sinh, truy vấn thành công và kỳ đầy đủ | 0 với nhãn đúng; bảng không có dòng nghiệp vụ | Đánh dấu là lỗi hệ thống |
| Dịch vụ lỗi hoặc timeout | Thông báo chưa tải được; không công bố chênh lệch mới | Thay số lỗi bằng 0 rồi báo giảm 100% |
| Một kỳ chưa nạp đủ | Cảnh báo chưa thể so sánh đầy đủ; cho biết kỳ bị ảnh hưởng | Vẫn tô màu “đạt” và xếp hạng đóng góp như số cuối cùng |
| Tổng đọc được nhưng chi tiết lỗi | Giữ nhãn tổng theo trạng thái thật; phần giải thích báo chưa khả dụng | Ghi “Khớp” khi chưa kiểm tra được bảng dòng |
| Tên khách hàng thiếu nhưng mã có | Hiện mã và nhãn thiếu mô tả; giữ số trong nhóm xác định được | Loại dòng tiền khỏi tổng vì không ghép được text |
| Khách hàng rỗng thật | Nhóm “Chưa xác định” có quy tắc và hành động chất lượng dữ liệu | Gán tùy tiện sang khách hàng phổ biến nhất |
| Ghi nhận muộn vào tháng đã đóng | Phiên dữ liệu mới, nêu điều chỉnh kỳ và đối chiếu lại | Giữ tổng cũ nhưng thêm dòng mới vào bảng |
| Hóa đơn và hủy ròng bằng 0 | Giữ đường xem hai dòng liên quan khi người dùng có quyền | Xóa mọi bằng chứng vì tổng ròng bằng 0 |
| Kết quả bị giới hạn Top N | Hiện phần còn lại và phạm vi của tổng | Tuyên bố các cột đang nhìn thấy là toàn bộ biến động |
| Đích chứng từ không mở được | Báo vấn đề điều hướng/quyền mà không phủ nhận kết quả phân tích đã đọc | Tự mở ứng dụng khác không cùng ý nghĩa đối tượng |

Ở dòng hủy của tình huống, N204002/10 và N204003/10 cộng bằng 0. Việc chúng không làm thay đổi KPI ròng **không** có nghĩa là không có hoạt động. Nếu muốn đếm hủy hoặc đếm số chứng từ, tạo chỉ tiêu riêng với định nghĩa riêng; không suy từ giá trị ròng.

## 11. Quy trình thực hành thiết kế và kiểm chứng

### Bước 1: Đóng băng câu hỏi và định nghĩa

Viết một câu hỏi có phạm vi:

> Với quyền U-ALL và phiên R20261203-01, vì sao giá trị thuần chứng từ lập hóa đơn tháng 11 cao hơn tháng 10/2026, và những dòng nào giải thích phần đóng góp của từng khách hàng?

Ghi hợp đồng ở mục 3 vào đặc tả. Mọi thay đổi measure, loại ngày, trạng thái hoặc tiền tệ phải được xem là thay đổi hợp đồng, không chỉ là chỉnh giao diện.

### Bước 2: Tính đáp án tham chiếu ngoài giao diện

Từ 13 dòng mẫu, xác định:

- Khóa và tổng hợp lệ của từng kỳ.
- Bảng bốn khách hàng và hai công ty.
- Tổng dòng âm, cặp hủy, số dòng và số chứng từ phân biệt.
- Số kỳ vọng của U-ALL, U-A và U-B.

Dùng các đáp án này làm mốc kiểm thử. Không lấy tổng của chính tile đang nghi ngờ làm đáp án duy nhất.

### Bước 3: Chọn luồng drill-down và đặc tả trường

Thiết kế luồng mặc định `KPI → khách hàng → dòng theo kỳ → chứng từ`. Thêm công ty để đối chiếu, không thêm mọi dimension chỉ vì nguồn có sẵn.

Với mỗi trường, ghi rõ nguồn logic, vai trò ngày, loại dữ liệu, mức chi tiết, quy tắc null, khóa ghép và quyền. Nếu chưa xác định được nguồn/ý nghĩa của lý do ghi giảm, để mục nhận định nghiệp vụ chưa xác minh; không tạo nội dung tự động như thể là dữ kiện nguồn.

### Bước 4: Tạo bản mẫu và kiểm tra hiểu đúng

Dùng wireframe ở mục 5, thử với người dùng nghiệp vụ:

- Họ có biết 700 là số của A chứ không phải toàn doanh nghiệp không?
- Họ có tìm được số tháng 10 của A không?
- Họ có phân biệt +300 đóng góp với +75% thay đổi của A không?
- Họ có thấy cặp +60/-60 và hiểu vì sao D vẫn là 100 không?

Nếu phải giải thích bằng lời mỗi lần, sửa nhãn và bố cục trước khi thêm biểu đồ.

### Bước 5: Ánh xạ sang cấu hình SAP thật

Kiểm tra tài liệu đúng release và metadata của nguồn/đích, sau đó ánh xạ hợp đồng vào report hoặc ứng dụng được chọn. Xác minh tên trường, annotation, khả năng filter, kiểu điều hướng và khóa đích trên hệ thống. Không copy tên logic của bài thành CDS hay target mapping rồi cho rằng triển khai đã hoàn thành.

### Bước 6: Kiểm thử bằng số và quyền

Chạy ma trận ở mục 12 cho từng danh tính thử được phép sử dụng. Lưu bằng chứng có cả ngữ cảnh, phiên dữ liệu và số kỳ vọng. Kiểm tra tổng/nhóm/dòng ở các bước khác nhau chứ không chỉ chụp trang đầu.

### Bước 7: Bàn giao cả những giới hạn chưa xử lý

Bản bàn giao cần có:

1. Hợp đồng KPI và phiên bản.
2. Wireframe cùng hành vi bộ lọc/lựa chọn.
3. Danh sách trường, mức chi tiết, khóa và nguồn logic.
4. Ma trận ánh xạ điều hướng và yêu cầu quyền.
5. Bộ dữ liệu kiểm thử, đáp án số và bằng chứng thực thi nếu đã chạy.
6. Danh sách hạn chế: chưa có snapshot lịch sử, chưa truyền được tham số nào, chưa có lý do nghiệp vụ nào, hoặc số chưa đối chiếu được.

Thiết kế trên giấy có thể hoàn thành mà chưa có tenant. Khi đó ghi **“Đã kiểm chứng số liệu mẫu; chưa xác minh cấu hình/runtime SAP”**, không ghi “Ứng dụng đã chạy đúng”.

## 12. Ma trận nghiệm thu có kết quả cụ thể

Bảng sau là tiêu chí của thiết kế trong bài. Kết quả chỉ được ghi PASS sau khi thật sự thực thi ở môi trường được phép; tài liệu này cung cấp **đáp án kỳ vọng**, không tự nhận đã chạy SAP.

| Mã | Phép thử | Kết quả kỳ vọng |
|---|---|---|
| T01 | U-ALL mở từ KPI, không chọn khách hàng | Cơ sở 1.000; hiện tại 1.240; +240; +24%; A100 và B200 |
| T02 | Đối chiếu nhóm khách hàng | A +300, B -90, C -70, D +100; tổng +240 |
| T03 | Chọn A rồi chuyển hai tab kỳ | Tháng 11: 2 dòng tổng 700; tháng 10: 2 dòng tổng 400; nhóm +300 |
| T04 | Chọn B, xem dòng tháng 11 | +300 và -40; tổng 260; giữ tham chiếu ghi giảm |
| T05 | Chọn D, xem tháng 11 | +100, +60, -60; 3 dòng; tổng 100; cặp hủy vẫn truy vết được |
| T06 | Đếm tháng 10 toàn phạm vi | 4 dòng, 3 chứng từ; không loại nhầm O101001/20 |
| T07 | Chỉ hiện Top 2 theo độ lớn chênh lệch | A +300, D +100, Còn lại -160; vẫn đối chiếu +240 |
| T08 | U-A mở cùng yêu cầu hai công ty | Chỉ A100: 750 → 960; +210; +28%; không lộ tổng B200 |
| T09 | U-B mở cùng yêu cầu | Chỉ B200: 250 → 280; +30; +12%; chỉ C và D |
| T10 | U-NONE mở hoặc sửa URL để thêm công ty | Không trả số ngoài quyền; không giả lập dữ liệu bằng 0 |
| T11 | Variant đích từng lưu B200, điều hướng hợp lệ vào A100 | Phạm vi hiệu lực đúng ngữ cảnh điều hướng theo quy tắc đã cấu hình, không âm thầm giữ B200 |
| T12 | Tạm gây lỗi truy vấn kỳ cơ sở trong môi trường thử | Không biến cơ sở thành 0; không công bố % tăng giả |
| T13 | Giả lập nhân đôi dòng khi ghép mô tả | Kiểm tra khóa/tổng phát hiện lỗi; không nghiệm thu dù biểu đồ hiển thị đẹp |
| T14 | Đổi tiền tệ hoặc loại ngày ở đích | Truyền đúng theo hợp đồng hoặc thông báo không tương thích; không coi số khác là cùng KPI |
| T15 | Xuất toàn bộ dòng tháng 11 với U-ALL | 9 dòng, tổng 1.240, cùng phiên và bộ lọc; ghi rõ đơn vị |
| T16 | Sang chứng từ rồi quay lại | Khôi phục lựa chọn/kỳ theo đặc tả; nếu dữ liệu được làm mới phải thông báo và tính lại nhất quán |

Có thể dùng một bản ghi kiểm thử như sau:

```text
TestId: T03
UserScope: U-ALL
Context: BILL_NET_V1; A100+B200; BillingDate; VND; R20261203-01
Selection: Customer A; detail period CURRENT
ExpectedRows: N201001/10, N201002/10
ExpectedAmountVND: 700000000
ExpectedGroupDeltaVND: 300000000
ExpectedComparison: baseline 400000000; +75%
Observed: điền khi thực thi
Evidence: tham chiếu bằng chứng được lưu ở nơi được phép
Result: NOT_RUN / PASS / FAIL
```

Không đưa dữ liệu khách hàng thật hoặc token truy cập vào bằng chứng chia sẻ. Ảnh chụp chỉ hữu ích khi thấy đủ ngữ cảnh; một ảnh 700 không có kỳ, đơn vị và khách hàng không đủ để chứng minh T03.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bấm A làm KPI thành 700 nhưng nhãn vẫn “Toàn bộ” | Lựa chọn phân tích âm thầm đổi phạm vi; người dùng so 700 với cơ sở 1.000 sai ngữ nghĩa | Giữ 1.240 ở vùng toàn phạm vi và 700/400 ở vùng A; nếu đổi KPI thì đồng thời đổi nhãn, hai kỳ và bộ lọc hiệu lực |
| Chỉ lấy khách hàng có ở tháng 10 | Ghép một chiều làm mất D mới phát sinh và thiếu +100 đóng góp | Dùng hợp khóa hai kỳ; xác nhận kỳ đầy đủ trước khi gán cơ sở D bằng 0 |
| Xóa gốc +60 nhưng vẫn tính hủy −60 | Trộn hai mô hình xử lý hủy, làm hiện tại sai còn 1.180 | Với hợp đồng bài này, giữ cả N204002/10 và N204003/10; kiểm tra lại tổng 1.240 và đường truy vết |
| Ghi Top 2 là “Tổng chênh lệch +400” | Bỏ nhóm B/C làm chênh lệch hiển thị cao hơn thực tế 160 | Đổi nhãn thành “Top 2 theo độ lớn”; thêm Còn lại −160 và đối chiếu toàn phạm vi +240 |
| Tổng tăng gấp đôi sau ghép mô tả | Quan hệ một-nhiều nhân dòng tiền; công thức SUM không tự bảo vệ mức chi tiết | Kiểm tra duy nhất khóa nguồn/chứng từ/dòng và cardinality; sửa điều kiện ghép thay vì DISTINCT tùy tiện |
| Kỳ cơ sở timeout được thay bằng 0 | Thiếu dữ liệu bị biến thành phát sinh mới, tạo phần trăm hoặc nhận định sai | Tách lỗi tải khỏi không có phát sinh; chặn so sánh mới, ghi kỳ bị lỗi và chỉ xác nhận sau khi tải đủ |
| Tile U-A nhận cache của U-ALL | Cache không có ngữ cảnh quyền có thể lộ tổng B200 dù bảng đã ẩn | Thực thi quyền ở máy chủ, tách cache đúng danh tính/phạm vi; kiểm tra API, export và đích chứng từ bằng U-A |
| Tìm được hai hóa đơn lớn rồi kết luận “tăng do giá bán” | Nhầm đóng góp số học với quan hệ nhân quả khi chưa có lượng/đơn giá | Ghi A đóng góp +300 cùng khóa chứng từ; tách giả thuyết giá/lượng và yêu cầu bằng chứng trước khi xác nhận |

## Bài thực hành

### Đề bài

Dùng đúng bộ dữ liệu ở mục 4 và hợp đồng mục 3; số tiền trong đề là triệu VND. Sáu bài độc lập, mỗi bài bắt đầu từ phiên `R20261203-01`, không kế thừa việc xóa/lọc dữ liệu ở bài trước; không thêm nguồn ngoài và chưa cần triển khai tenant.

1. Vẽ màn hình cho U-ALL gồm bốn vùng: ngữ cảnh/KPI, đóng góp, dòng chứng từ và kiểm chứng. Ghi chính xác những gì thay đổi khi chọn D. Viết thêm một kết luận ba câu: phần đã được chứng minh bằng số, phần chưa xác minh nguyên nhân và việc kiểm tra tiếp theo.
2. Tính tổng theo công ty cho cả hai kỳ và đóng góp của từng công ty vào chênh lệch tổng.
3. Một thiết kế chỉ hiện A và D rồi ghi “Tổng đóng góp +400”. Sửa số/nhãn để người dùng không hiểu nhầm +400 là chênh lệch KPI.
4. Phân tích hai lỗi độc lập, đều bắt đầu từ dữ liệu gốc: (a) bỏ N204002 = +60 vì bị hủy nhưng vẫn giữ N204003 = -60; (b) loại cả cặp khỏi bảng để bảng ngắn hơn. Với mỗi trường hợp, tính KPI/chênh lệch, kết luận khả năng giải thích và đề xuất cách sửa.
5. Thiết kế điều hướng cho N202002/10, dòng ghi giảm -40 của A100/B tham chiếu N202001/10. Liệt kê thông tin phải xác minh với ứng dụng đích, không tự bịa tên field hoặc semantic object.
6. U-A chỉ được đọc A100, có cơ sở 750 và hiện tại 960. Viết ba thử nghiệm chứng minh U-A không đọc được B200 bằng cách sửa URL, xuất dữ liệu hoặc mở trực tiếp chứng từ N203001/10; ghi điều kiện PASS/FAIL và dữ liệu không được lộ.

<details>
<summary>Gợi ý đáp án 6 bài thực hành</summary>

**Bài 1.** Khi chọn D, tổng toàn phạm vi vẫn 1.240 nếu dùng wireframe của bài; vùng lựa chọn hiển thị cơ sở 0, hiện tại 100, chênh lệch +100, “Mới phát sinh”. Tháng 11 có ba dòng +100/+60/-60, tháng 10 không có dòng nhưng bộ dữ liệu xác nhận kỳ đầy đủ. Nhãn khách hàng D phải xuất hiện ở vùng chi tiết. Kết luận mẫu:

> Trong phiên R20261203-01 và phạm vi A100+B200, giá trị tháng 11 là 1.240 triệu VND, tăng 240 triệu VND so với tháng 10; A và D đóng góp +400, B và C bù trừ -160. Các dòng chứng từ và cặp hủy cộng khớp, nhưng dữ liệu này chưa chứng minh mức tăng do giá hay lượng. Cần xem thêm lượng, đơn giá và bằng chứng điều chỉnh nghiệp vụ trước khi gán nguyên nhân kinh doanh.

**Bài 2.**

| Công ty | Tháng 10 | Tháng 11 | Chênh lệch |
|---|---:|---:|---:|
| A100 | 750 | 960 | +210 |
| B200 | 250 | 280 | +30 |
| Tổng | 1.000 | 1.240 | +240 |

A100 gồm A và B: tháng 11 là 700 + 260 = 960. B200 gồm C và D: 180 + 100 = 280. Tỷ lệ thay đổi theo công ty lần lượt là 28% và 12%, không cộng hai tỷ lệ để ra 24%.

**Bài 3.** Ghi “Top 2 theo độ lớn chênh lệch: +400; nhóm còn lại: -160; chênh lệch toàn phạm vi: +240”. Có thể thêm dòng Còn lại vào biểu đồ. Không đổi số +400 thành +240 khi vẫn giữ nhãn chỉ A và D.

**Bài 4, trường hợp (a).** Bỏ dòng +60 nhưng giữ -60 làm hiện tại giảm sai còn 1.180, chênh lệch còn +180 và tỷ lệ còn +18%. Cả KPI và phần đóng góp của D đều thiếu 60. Với hợp đồng mẫu, phải giữ cặp gốc/hủy có dấu. Nếu doanh nghiệp chọn một mô hình loại cả cặp, phải định nghĩa lại rõ ràng và vẫn có đường truy vết; không kết hợp hai mô hình nửa vời.

**Bài 4, trường hợp (b).** Bỏ cả +60 và -60 không làm đổi tổng tiền 1.240, chênh lệch +240 và +24%, nhưng che hoạt động hủy; người dùng không còn chứng minh được đầy đủ vì sao chứng từ đó có ảnh hưởng ròng bằng 0. Bảng chính có thể cung cấp chế độ rút gọn, nhưng phải công bố bộ lọc và có đường xem cặp liên quan. Số dòng của tập rút gọn là 7, không được báo là 9 dòng đầy đủ.

**Bài 5.** Xác minh loại đối tượng đích, khóa đầy đủ theo metadata, nguồn/client liên quan, mapping, chế độ chỉ xem, quyền của người dùng, cách hiển thị chứng từ ghi giảm và liên kết đến N202001/10. Nếu đích hiển thị giá trị/tiền tệ/ngày khác KPI thì cần chỉ rõ khác biệt. Không chỉ truyền số N202002 rồi mặc định đã đúng chứng từ.

**Bài 6.** Với U-A: thử yêu cầu B200 trực tiếp vẫn bị chặn; export không chứa C/D hoặc tổng B200; liên kết chứng từ N203001/10 không làm lộ chi tiết ngoài quyền. Đồng thời kiểm tra trang thường của U-A vẫn có đúng 960 và không có “phần còn lại” giúp suy ra B200. Nếu chỉ ẩn các dòng trên giao diện trong khi API vẫn trả dữ liệu, phép thử FAIL.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhóm chứng từ có tổng tiền ròng bằng 0 không đồng nghĩa với không có hoạt động nghiệp vụ?
2. Phân biệt thời điểm giao diện vừa truy vấn với mốc dữ liệu nguồn đã được bao phủ. Hai thời điểm giống nhau có tự chứng minh kỳ đầy đủ không?
3. Vì sao khóa đầy đủ cho bảng phân tích chưa chắc đủ để điều hướng đến đúng đối tượng trong ứng dụng đích?
4. Khi tên khách hàng bị thiếu nhưng mã, tiền tệ và số tiền vẫn hợp lệ, nên giữ hay bỏ dòng? Vì sao?
5. Hai nhóm có tỷ lệ đúng hạn 90% và 1,11% có được cộng hoặc lấy trung bình đơn giản để thành tỷ lệ toàn bộ không? Cần giữ những dữ kiện nào?

<details>
<summary>Gợi ý đáp án 5 câu tự kiểm tra</summary>

1. Giá trị ròng là kết quả bù trừ, không phải số lần hoạt động. Một hóa đơn và dòng hủy có thể cộng bằng 0 nhưng vẫn là hai dấu vết cần giữ; muốn đếm hủy phải dùng chỉ tiêu riêng.
2. Thời điểm truy vấn chỉ nói lúc yêu cầu đọc được gửi; mốc nguồn bao phủ nói những chứng từ/ngày nghiệp vụ đã được đưa vào bộ dữ liệu. Kể cả nhãn thời gian giống nhau cũng cần bằng chứng quy trình nạp và đối chiếu để xác nhận đầy đủ, không tự suy từ đồng hồ giao diện.
3. Khóa phân tích phục vụ định danh dòng trong mô hình nguồn; ứng dụng đích có thể định danh đối tượng ở mức đầu chứng từ hoặc cần trường bổ sung theo metadata. Phải xác minh và ánh xạ đúng, rồi kiểm tra quyền tại đích; không chỉ truyền số chứng từ và tin vào tên trường giống nhau.
4. Giữ tiền ở nhóm xác định được bằng mã và báo thiếu mô tả, vì thiếu text không làm phát sinh biến mất. Nếu loại dòng theo kết quả ghép text, KPI bị mất tiền; cần sửa quan hệ ghép hoặc dữ liệu mô tả thay vì làm sạch bằng cách xóa giao dịch.
5. Không; mỗi tỷ lệ có mẫu số khác nhau. Phải giữ tử số và mẫu số rồi tính lại ở toàn phạm vi: với ví dụ 9/10 và 1/90 ở mục 3.3, tổng là 10/100 = 10%, không phải 91,11% hoặc khoảng 45,56%.

</details>

## Checklist nghiệm thu thiết kế

- [ ] KPI có định nghĩa, measure và phiên bản, không bị nhầm với một chỉ tiêu kế toán/kinh doanh khác.
- [ ] Hai kỳ dùng đúng vai trò ngày, phạm vi quyền, trạng thái, tiền tệ và phiên dữ liệu đã công bố.
- [ ] Khóa dòng và quan hệ bổ sung thuộc tính không làm nhân hoặc mất tiền.
- [ ] Tổng nhóm và tổng dòng có thể đối chiếu về KPI; Top N/phân trang không giả làm tập đầy đủ.
- [ ] Khách hàng mới, khách hàng ngừng phát sinh, dòng âm và cặp hủy không biến mất ngoài ý muốn.
- [ ] Chênh lệch tuyệt đối, phần trăm và điểm phần trăm không dùng lẫn nhãn.
- [ ] Lựa chọn đang áp dụng được nhìn thấy; tổng toàn phạm vi khác tổng nhóm được chọn.
- [ ] Không coi đóng góp số học là nguyên nhân đã xác minh.
- [ ] Điều hướng được kiểm tra ở cả nguồn và đích, bao gồm khóa, bộ lọc, tiền tệ và quyền.
- [ ] Không có số ngoài quyền bị lộ qua tổng, phần còn lại, cache, URL hoặc export.
- [ ] Lỗi tải, thiếu dữ liệu và thiếu quyền không bị chuyển thành 0.
- [ ] Bằng chứng thử ghi rõ kỳ, đơn vị, người dùng/phạm vi thử và phiên dữ liệu.
- [ ] Các khả năng chưa triển khai được ghi là hạn chế; không nhận đã chạy runtime SAP khi chỉ kiểm chứng dữ liệu mẫu.

**Điểm cốt lõi:** một màn hình chi tiết tốt không chỉ giúp nhìn thấy biến động. Nó giữ nguyên ý nghĩa của KPI trong suốt hành trình từ tổng, qua nhóm, xuống dòng chứng từ và sang ứng dụng nghiệp vụ; mọi mức đều có thể giải thích được bằng số, bằng ngữ cảnh và trong đúng phạm vi quyền.

## Tài liệu tham khảo

Các nguồn được dùng để kiểm tra khái niệm sản phẩm và framework; số liệu, mã logic, wireframe, quy tắc hợp đồng và bộ kiểm thử trong bài là tình huống học tập do bài xây dựng. Cần chọn đúng phiên bản tài liệu trước khi chuyển thành cấu hình triển khai.

1. [SAP Learning: Configuring Analytical Apps](https://learning.sap.com/courses/sap-fiori-system-administration-1/configuring-analytical-apps_f4b166a1-7fe6-48f6-a987-f54eccca21fd) — Bối cảnh Smart Business, KPI, evaluation, tile, drill-down và kiểm tra thông tin cấu hình theo phiên bản SAP S/4HANA.
2. [SAPUI5: Analytical List Page](https://help.sap.com/docs/SAPUI5/7d0efeaa9ccd4731afb386284cfdc3a9/3d33684b08ca4490b26a844b6ce19b83.html) — Phân tích từng bước, chart/table và các thành phần ALP; tham chiếu tài liệu OData V4 và kiểm tra giới hạn liên quan.
3. [SAP Learning: Examining the Analytical List Page](https://learning.sap.com/courses/developing-an-sap-fiori-elements-app-based-on-a-cap-odata-v4-service/examining-the-analytical-list-page_bfcfe9ae-c714-4213-8f44-323ca5598dc1) — Vai trò của kết hợp góc nhìn phân tích với dữ liệu đối tượng nghiệp vụ.
4. [SAPUI5: Navigation to an App (Inbound Navigation)](https://help.sap.com/docs/SAPUI5/3f47ec0c79a547aeaa23090b74c9520c/c337d8bde8c544598969c8e4edaab262.html) — Xử lý ngữ cảnh đầu vào, filter bar và deep linking; không suy đoán dựa trên tên trường gần giống.
5. [SAP Learning: Configuring External Navigation](https://learning.sap.com/courses/developing-an-sap-fiori-elements-app-based-on-a-cap-odata-v4-service/configuring-external-navigation_dd4d7f6f-7857-4604-b993-70012c702c3f) — Cấu hình đích, outbound navigation và truyền ngữ cảnh trong Fiori elements cho OData V4.
6. [SAP Fiori Design Guidelines: Filter Bar](https://www.sap.com/design-system/fiori-design-web/v1-139/ui-elements/filter-bar) — Vai trò bộ lọc trong việc xác định dữ liệu được tải và hiển thị; đối chiếu với guideline tương ứng phiên bản sử dụng.
