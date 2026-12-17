# Xác định báo cáo, kế hoạch và sản phẩm dữ liệu cần bàn giao

> Bắt đầu một yêu cầu phân tích SAP bằng câu hỏi người dùng cần quyết định gì và phải nhận được bằng chứng nào để tin vào số liệu. Một story đẹp, một bảng kế hoạch nhập được và một tập dữ liệu tái sử dụng là ba đầu ra khác nhau; chúng có thể dùng chung dữ liệu nhưng không thể nghiệm thu thay cho nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại yêu cầu thành báo cáo phân tích, đầu ra lập kế hoạch hoặc sản phẩm dữ liệu, kể cả khi một yêu cầu chứa cả ba loại.
- Mô tả đơn vị chi tiết, chỉ tiêu, thời điểm dữ liệu, phiên bản và quyền truy cập của từng đầu ra.
- Lập danh sách bàn giao có người chịu trách nhiệm, bằng chứng đối chiếu và điều kiện nghiệm thu.
- Phát hiện tình huống tổng số đúng nhưng sản phẩm vẫn sai do sai phạm vi, sai thời điểm, mất dấu chứng từ hoặc lộ dữ liệu.

Bài học tập trung vào việc xác định **sản phẩm phân tích SAP cần bàn giao**, chưa hướng dẫn cấu hình kết nối, thiết kế CDS hay xây dựng mô hình vật lý. Các số liệu và mã đối tượng trong ví dụ là dữ liệu học tập giả lập, không phải cấu hình của một hệ thống SAP thực tế.

## 1. Ba loại đầu ra không nên gọi chung là “dashboard”

### 1.1. Báo cáo: trả lời một câu hỏi với phạm vi xác định

Báo cáo biến dữ liệu thành thông tin người dùng có thể đọc và kiểm tra. Ví dụ: bộ phận tài chính cần doanh thu thuần tháng 11 theo company code, kênh bán hàng và khách hàng; khi thấy chênh lệch, họ phải truy được các dòng chứng từ cấu thành số tổng.

Sản phẩm bàn giao không chỉ là biểu đồ. Nó bao gồm:

- Định nghĩa chỉ tiêu và quy tắc cộng gộp.
- Bộ lọc mặc định, bộ lọc được phép đổi và phạm vi dữ liệu thực tế.
- Cách hiển thị đơn vị, tiền tệ, kỳ báo cáo và thời điểm cập nhật.
- Đường truy nguồn hoặc bảng bằng chứng phục vụ kiểm tra.
- Quyền sử dụng báo cáo và quyền đọc dữ liệu phía dưới.

Một báo cáo vận hành có thể cần dữ liệu mới hơn báo cáo quản trị cuối kỳ. Vì vậy, “xem được doanh thu” chưa đủ để chọn nơi triển khai hoặc cam kết độ mới.

### 1.2. Kế hoạch: cho phép tạo và quản trị giá trị tương lai

Đầu ra lập kế hoạch không chỉ hiển thị mục tiêu. Người dùng có thể nhập, sao chép, phân bổ hoặc tính lại số liệu kế hoạch trong một phạm vi có kiểm soát. Phải xác định ai được sửa, sửa phiên bản nào, khi nào khóa và phiên bản nào được dùng để so với actual.

Trong SAP Analytics Cloud, planning model và các thao tác lập kế hoạch là các khả năng riêng cần xem xét khi thiết kế giải pháp. Data action có thể thực hiện thay đổi có cấu trúc lên dữ liệu kế hoạch, chẳng hạn sao chép hoặc phân bổ; một bảng hiển thị ngân sách không tự động chứng minh đã có quy trình planning. Tham khảo [Learn About Planning Model Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bc9f0eb2da1848dd9d3925ec29337e9f.html) và [Get Started with Data Actions for Planning](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/LATEST/en-US/2850221adef14958a4554ad2860ff412.html).

Ví dụ đầu ra: kế hoạch doanh thu tháng 11 theo company code và kênh, có phiên bản `Budget_Approved`, phiên bản `Forecast_Working`, người được nhập từng đơn vị và quy tắc chốt số. Các nhãn phiên bản này là quy ước của tình huống, không phải tên mặc định bắt buộc của SAP.

**Ranh giới quan trọng:** ghi kế hoạch vào mô hình phân tích không đồng nghĩa đã ghi ngược chứng từ vào SAP S/4HANA. Nếu cần tích hợp ngược, phải có yêu cầu, cơ chế, quyền và nghiệm thu riêng.

### 1.3. Sản phẩm dữ liệu: một đầu vào đáng tin để nhiều nơi tiêu thụ

Sản phẩm dữ liệu là tập dữ liệu được bàn giao cùng ý nghĩa nghiệp vụ, phạm vi, điều kiện sử dụng, chất lượng và trách nhiệm vận hành. Nó có thể được một báo cáo, một quy trình planning hoặc ứng dụng khác sử dụng mà không phải hỏi lại toàn bộ logic nguồn.

Ví dụ: sản phẩm `RevenueActual_v1` cung cấp doanh thu actual đã chuẩn hóa quy tắc dấu, gồm company code, kỳ, kênh, khách hàng, tiền tệ, số tiền và định danh dòng chứng từ. Tên này chỉ là tên logic minh họa, không khẳng định có đối tượng SAP tiêu chuẩn tương ứng.

Cần phân biệt hai cách dùng từ:

- **Khái niệm bàn giao:** đội dự án quy định một tập dữ liệu có hợp đồng sử dụng và chủ sở hữu.
- **Đối tượng trong sản phẩm SAP:** SAP Business Data Cloud có cơ chế làm việc với data product và data package. Việc dùng một view tự xây không tự biến nó thành data product được quản trị bởi cơ chế đó. Khả năng kích hoạt, cài đặt hoặc tiêu thụ phải kiểm tra theo formation, quyền và cấu hình thực tế. Xem [Working with Data Products](https://help.sap.com/docs/SAP_BUSINESS_DATA_CLOUD/f7acf8c9dad54e99b5ce5ebc633ed8e1/fcf9975b49ea4adeb837e4be16116175.html).

### 1.4. Bảng phân loại nhanh

| Yêu cầu thực tế | Loại đầu ra chính | Bằng chứng quan trọng khi bàn giao |
|---|---|---|
| “Xem doanh thu thuần tháng này và giải thích số tổng” | Báo cáo | Số tổng, lọc, drill-down và đối chiếu chứng từ |
| “Trưởng vùng nhập forecast rồi chốt bản dùng chung” | Kế hoạch | Lưu phiên bản, quyền nhập, khóa số và kiểm tra công thức |
| “Cung cấp cùng định nghĩa doanh thu cho nhiều ứng dụng” | Sản phẩm dữ liệu | Hợp đồng dữ liệu, khóa, lịch cập nhật, quyền và chủ sở hữu |
| “So actual với kế hoạch và cho sửa forecast” | Báo cáo + kế hoạch | Hai đầu ra có nghiệm thu riêng và quy tắc so sánh thống nhất |
| “Một dashboard cho toàn tập đoàn” | Chưa đủ thông tin | Cần xác định người dùng, quyết định, dữ liệu và quyền trước |

## 2. Chuyển lời yêu cầu thành danh mục bàn giao

Đừng bắt đầu bằng danh sách công cụ. Hãy lập một dòng riêng cho mỗi đầu ra mà người dùng sẽ sử dụng hoặc đội vận hành phải tiếp nhận.

### 2.1. Mẫu đăng ký một đầu ra

| Thuộc tính | Nội dung cần chốt | Ví dụ trong yêu cầu doanh thu |
|---|---|---|
| Mã và tên đầu ra | Định danh ổn định trong phạm vi dự án | `R01 – Actual so với kế hoạch tháng` |
| Người dùng và quyết định | Ai dùng, để làm gì, vào thời điểm nào | Controller giải thích chênh lệch trước họp tháng |
| Loại đầu ra | Báo cáo, kế hoạch, sản phẩm dữ liệu hoặc phối hợp | Báo cáo, dùng dữ liệu từ `D01` và `P01` |
| Phạm vi | Công ty, tổ chức, kỳ và loại nghiệp vụ | Company code 1000, kỳ 11/2026 |
| Độ chi tiết | Một dòng hoặc một ô biểu diễn gì | Ô: company code × tháng × kênh × phiên bản |
| Chỉ tiêu | Công thức, dấu, đơn vị, cách xử lý thiếu dữ liệu | Actual thuần, Plan, Actual − Plan |
| Mốc dữ liệu | Kỳ nghiệp vụ, mốc chụp, thời gian làm mới | Chốt actual tại 08:00 ngày 01/12, UTC+07:00 |
| Quyền | Quyền xem, nhập, chốt và quản trị | Controller chỉ xem; planner chỉ sửa vùng được giao |
| Đầu vào | Nguồn nghiệp vụ và đối tượng cung cấp cần xác minh | Dữ liệu chứng từ actual và planning model |
| Bằng chứng | Cách chứng minh đúng | Bảng đối chiếu theo chứng từ và theo tổng |
| Chủ sở hữu | Người chốt nghiệp vụ và người nhận vận hành | Finance owner và Analytics operations |
| Điều kiện hoàn thành | Kết quả đo được, không chỉ “đã demo” | Đối chiếu đạt, quyền đạt, hướng dẫn xử lý lỗi đầy đủ |

Nếu chưa biết một thuộc tính, ghi **chưa chốt** cùng người cần quyết định. Không đổi sự thiếu thông tin thành một giả định ngầm rồi cam kết giao sản phẩm.

### 2.2. Tách một câu yêu cầu thành ba đầu ra

Yêu cầu ban đầu: “Làm dashboard doanh thu và ngân sách để các vùng tự điều chỉnh dự báo.”

Danh sách hợp lý hơn:

1. `D01`: actual doanh thu thuần có định nghĩa và đối chiếu thống nhất.
2. `P01`: mô hình forecast cho phép nhập theo vùng, có phiên bản và quy tắc khóa.
3. `R01`: báo cáo so sánh actual, budget và forecast, thể hiện rõ kỳ, phiên bản và mức độ mới.

Không nhất thiết phải triển khai cả ba thành ba hệ thống khác nhau. Tách đầu ra nhằm làm rõ nghĩa vụ bàn giao, không nhằm tạo thêm kiến trúc hoặc công việc không cần thiết.

## 3. Chốt ngữ nghĩa trước khi chọn công cụ SAP

### 3.1. Xác định “một dòng” và “một ô”

Độ chi tiết, hay grain, quyết định cách đọc khóa và cộng số liệu. Dữ liệu actual có thể ở mức dòng chứng từ; kế hoạch có thể chỉ ở mức tháng và kênh. Báo cáo so sánh cần đưa chúng về mức chung trước khi tính chênh lệch.

Ví dụ:

- Actual: company code × năm tài chính × số chứng từ × dòng chứng từ.
- Plan: phiên bản × tháng × company code × kênh.
- Báo cáo: tháng × company code × kênh, với actual đã tổng hợp.

Nếu nối một số Plan = 220 vào từng dòng actual rồi cộng Plan, kết quả có thể bị nhân nhiều lần. Việc báo cáo có đủ cột không bảo đảm đúng grain.

Khóa thực tế phải phù hợp đối tượng nguồn. Trong tình huống có nhiều SAP system hoặc client, định danh chứng từ có thể cần bổ sung ngữ cảnh nguồn; không mặc định số chứng từ đơn lẻ là duy nhất toàn doanh nghiệp.

### 3.2. Viết rõ công thức và điều kiện áp dụng

Với doanh thu thuần trong ví dụ, tiền tệ là triệu VND và số tiền đã có dấu:

```text
Actual_thuần = Tổng signed_amount của các dòng thuộc phạm vi đã chốt
Chênh_lệch = Actual_thuần - Plan
Tỷ_lệ_hoàn_thành = Actual_thuần / Plan × 100%, khi Plan > 0
```

Phải bổ sung cách xử lý Plan bằng 0, Plan âm và thiếu phiên bản. Trong bài này, khi Plan không lớn hơn 0, tỷ lệ hoàn thành hiển thị “không áp dụng” và vẫn trình bày số actual, plan, chênh lệch; không tự gán tỷ lệ bằng 0%.

Đây là quy tắc giả lập của bài học. Với dữ liệu triển khai, cần làm rõ doanh thu đang nói đến số liệu billing, số đã ghi nhận kế toán hay một định nghĩa quản trị. Không gọi chúng là cùng một chỉ tiêu chỉ vì đều có chữ “revenue”.

### 3.3. Phân biệt các mốc thời gian

Một dòng có thể có ngày chứng từ, ngày hạch toán, kỳ tài chính, thời điểm thay đổi ở nguồn và thời điểm đến hệ thống phân tích. Chúng phục vụ các câu hỏi khác nhau.

Hợp đồng bàn giao phải trả lời:

- Kỳ được chọn theo trường nào và theo biến thể năm tài chính nào?
- Dữ liệu chụp tại thời điểm nào, theo múi giờ nào?
- Nếu có chứng từ đến muộn hoặc điều chỉnh sau mốc chụp, báo cáo cập nhật lại hay giữ bản chốt?
- Người dùng phân biệt được số sơ bộ với số đã chốt không?

Không so dữ liệu actual của kho lúc 08:00 với nguồn giao dịch lúc 08:15 rồi kết luận ngay pipeline làm thiếu dữ liệu. Trước hết phải quy về cùng phạm vi và cùng mốc đối chiếu.

### 3.4. Quyền ở giao diện không thay thế quyền dữ liệu

Được mở story không có nghĩa được xem mọi company code. Được xem actual cũng không có nghĩa được ghi forecast. Với planning, còn phải kiểm tra phạm vi dữ liệu được sửa và trạng thái khóa.

SAP Analytics Cloud có data locking để ngăn thay đổi dữ liệu ở các giai đoạn của quy trình planning. Tuy nhiên, khóa dữ liệu và quyền truy cập là hai vấn đề cần thiết kế, kiểm thử riêng. Không dùng ảnh chụp một ô read-only để thay cho toàn bộ bằng chứng phân quyền. Xem [Configuring Data Locking](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e07d46e950794d5a928a9b16d1394de6.html).

## 4. Đặt các khả năng SAP vào đúng vai trò

Ở giai đoạn xác định bàn giao, ghi **vai trò ứng viên** chứ chưa tuyên bố kiến trúc đã được duyệt.

| Khả năng trong bối cảnh module | Câu hỏi cần trả lời khi xác định đầu ra |
|---|---|
| Chứng từ trong hệ thống SAP nguồn | Chỉ tiêu có thể đối chiếu với nghiệp vụ và chứng từ nào? |
| CDS hoặc giao diện cung cấp dữ liệu | Đối tượng nào phù hợp cho phân tích/trích xuất trong phiên bản nguồn, quyền và cơ chế hỗ trợ thực tế? |
| SAP Datasphere | Có cần mô hình ngữ nghĩa, kết hợp dữ liệu hoặc cung cấp dữ liệu cho nhiều bên tiêu thụ không? |
| SAP BW/4HANA hiện có | Có dữ liệu lịch sử và logic đã kiểm chứng cần sử dụng lại không? |
| SAP Business Data Cloud | Có data product phù hợp và đủ điều kiện sử dụng trong landscape thực tế không? |
| SAP Analytics Cloud | Đầu ra cần hiển thị phân tích, nhập kế hoạch hay cả hai? |

Không mặc định một CDS bất kỳ có thể dùng cho mọi kiểu trích xuất. Tên đối tượng, cơ chế hỗ trợ, delta, quyền và phạm vi release phải được xác minh ở bước thiết kế tương ứng. Tương tự, không ghi “dùng Business Data Cloud” như bằng chứng rằng dữ liệu doanh thu cần thiết đã có sẵn.

Luồng tư duy để chốt danh mục bàn giao:

```mermaid
flowchart TD
    A["Quyết định nghiệp vụ"] --> B["Câu hỏi và người sử dụng"]
    B --> C["Phân loại đầu ra"]
    C --> D["Chỉ tiêu và độ chi tiết"]
    D --> E["Nguồn cùng mốc dữ liệu"]
    E --> F["Quyền và phiên bản"]
    F --> G["Danh mục bàn giao"]
    G --> H["Đối chiếu và nghiệm thu"]
    H --> I["Bàn giao vận hành"]
```

Sơ đồ này mô tả quá trình xác định đầu ra, không phải sơ đồ triển khai kỹ thuật bắt buộc.

## 5. Sản phẩm mẫu: bộ bàn giao doanh thu tháng 11

### 5.1. Bối cảnh và dữ liệu đầu vào

Công ty giả lập An Minh dùng company code `1000`, năm tài chính trong ví dụ trùng năm dương lịch. Finance owner muốn giải thích actual tháng 11/2026 so với kế hoạch đã duyệt. Planner cần chuẩn bị forecast mới nhưng không được sửa budget đã chốt.

Quy ước dữ liệu học tập:

- Tất cả số tiền tính bằng **triệu VND**; không có thuế hoặc chuyển đổi tiền tệ trong tình huống.
- Các dòng dưới đây là dữ liệu doanh thu đã chuẩn hóa dấu và đã được Finance owner chấp nhận cho bài toán này.
- Mốc actual ban đầu: **08:00 ngày 01/12/2026, UTC+07:00**.
- Các dòng đều có kỳ nghiệp vụ tháng 11; giờ sẵn có thể hiện thời điểm được phép đưa vào bản chụp của bài toán.
- Có một kênh `DIRECT`; budget của company code 1000, kênh DIRECT, tháng 11 là **220**.

| Dòng định danh giả lập | Nội dung | signed_amount | Giờ sẵn có ngày 01/12 | Thuộc bản chụp 08:00? |
|---|---|---:|---|---|
| `1000/2026/INV001/001` | Doanh thu | +120 | 07:40 | Có |
| `1000/2026/INV002/001` | Doanh thu | +80 | 07:42 | Có |
| `1000/2026/CR001/001` | Điều chỉnh giảm | -10 | 07:45 | Có |
| `1000/2026/INV003/001` | Doanh thu ban đầu | +50 | 07:46 | Có |
| `1000/2026/REV003/001` | Đảo dòng INV003 | -50 | 07:50 | Có |
| `1000/2026/INV004/001` | Dòng đến sau mốc chụp | +20 | 08:05 | Không |

Trong quy tắc tình huống, cặp +50 và -50 đều được giữ để có dấu vết; tổng ròng của cặp bằng 0. Nếu một thiết kế muốn loại cặp đã đảo, phải chứng minh kết quả và dấu vết tương đương theo hợp đồng được duyệt, không được loại một phía tùy tiện.

### 5.2. Danh mục đầu ra được chốt

| Mã | Đầu ra | Nội dung phải có | Người chấp nhận |
|---|---|---|---|
| `D01` | `RevenueActual_v1` | Dữ liệu actual có dấu, grain dòng chứng từ, company code, kỳ, kênh, tiền tệ và mốc chụp | Finance data owner |
| `P01` | Kế hoạch doanh thu | Budget đã duyệt 220 chỉ đọc; forecast làm việc có quyền nhập và quy tắc chốt riêng | Planning owner |
| `R01` | Báo cáo actual so với budget | Actual, budget, chênh lệch, tỷ lệ; truy nguồn về D01; hiện mốc dữ liệu | Controller |
| `O01` | Hồ sơ vận hành | Lịch cập nhật đã thỏa thuận, kiểm tra dữ liệu đến muộn, người xử lý lỗi và cách xác định bản chốt | Analytics operations |

`O01` không phải một sản phẩm phân tích thứ tư để người dùng kinh doanh thao tác hằng ngày. Nó là hồ sơ cần nhận để các đầu ra còn lại tiếp tục đáng tin sau buổi demo.

### 5.3. Tính kết quả mong đợi

Tại mốc 08:00:

```text
Actual = 120 + 80 - 10 + 50 - 50 = 190
Budget = 220
Chênh lệch = 190 - 220 = -30
Tỷ lệ hoàn thành = 190 / 220 × 100% ≈ 86,36%
```

Khi hiển thị, báo cáo ghi actual 190, budget 220, thiếu 30 so với budget. Công thức chênh lệch vẫn là actual trừ plan; không đảo dấu vì muốn tô màu “thiếu” cho thuận mắt.

Actual và budget ở đây cùng toàn kỳ tháng 11 theo quy ước bài tập. Tuy nhiên actual 190 là bản chụp sơ bộ tại mốc 08:00, chưa phải lời khẳng định kỳ đã khóa sổ. Nếu đem actual giữa tháng so với budget cả tháng trong tình huống khác, phải ghi rõ đó là tiến độ đạt kế hoạch, không trình bày như so sánh hai kỳ hoàn tất tương đương.

### 5.4. Ba điểm phân tích quyết định chất lượng bàn giao

**Điểm 1 — Chứng từ đảo không được làm mất tính đúng của số ròng.** Nếu lọc bỏ dòng +50 nhưng vẫn giữ -50, actual còn 140 và báo cáo sai 50. Nếu bỏ dòng -50 nhưng giữ +50, actual thành 240. Chỉ nhìn tổng sau một lần chạy không giải thích được lỗi; cần xem cả cặp và quy tắc lấy dữ liệu.

**Điểm 2 — Budget không được nhân theo số dòng actual.** Có năm dòng actual trong bản chụp. Nối budget 220 vào từng dòng rồi cộng cho ra 1.100, không phải 220. Giải pháp ở mức yêu cầu là chốt grain so sánh và yêu cầu mô hình/ truy vấn không nhân số liệu kế hoạch; bài này không áp đặt cách triển khai vật lý.

**Điểm 3 — Quyền và bản chốt phải tách khỏi công thức.** Planner được sửa forecast của company code 1000 nhưng không được sửa `Budget_Approved`. Controller được xem cả hai nhưng không nhập. Kết quả 86,36% đúng không làm hợp lệ việc một tài khoản chỉ được xem vẫn sửa được budget.

### 5.5. Ngoại lệ: dòng đến lúc 08:05

Nguồn lúc 08:10 có thêm +20, nên tổng theo cùng quy tắc lên 210. Chênh lệch so với bản chụp 08:00 là 20. Đây là chênh lệch cần phân loại theo mốc dữ liệu, không tự động là lỗi mất dữ liệu.

Finance owner cần chốt một trong hai cách sử dụng, không để đội triển khai tự đoán:

1. **Bản chụp giữ nguyên:** R01 tiếp tục trình bày 190 và mốc 08:00; +20 được ghi nhận là điều chỉnh sau mốc để xử lý trong bản tiếp theo.
2. **Bản được làm mới có phiên bản:** phát hành bản mới sau khi lấy đủ +20 và đối chiếu lại; actual 210, chênh lệch -10, tỷ lệ khoảng 95,45%. Bản mới phải có định danh/mốc riêng và không âm thầm thay thế bằng chứng của bản cũ.

Trong bộ bàn giao ban đầu, chọn cách 1 cho cuộc họp dựa trên bản 08:00, đồng thời O01 ghi quy trình xin duyệt bản điều chỉnh. Đây là quyết định giả lập của tình huống, không phải hành vi mặc định của SAP.

### 5.6. Ma trận nghiệm thu tối thiểu cho bộ đầu ra

| Mã kiểm tra | Thao tác/đối chiếu | Kết quả mong đợi | Bằng chứng lưu |
|---|---|---|---|
| `A01` | Tổng D01 với mốc 08:00 | 5 dòng, tổng 190 | Danh sách khóa dòng và tổng kiểm soát |
| `A02` | Kiểm tra cặp INV003/REV003 | +50 và -50, ròng 0 | Hai dòng cùng dấu vết liên quan |
| `A03` | Tổng hợp về company code × tháng × kênh | Actual 190, budget duy nhất 220 | Bảng tại grain so sánh |
| `A04` | Mở R01 với phạm vi mặc định | -30 và khoảng 86,36%; hiện triệu VND, kỳ và mốc 08:00 | Kết quả truy vấn và màn hình có bộ lọc |
| `A05` | Planner nhập forecast được giao | Lưu được trong phiên bản làm việc, không đổi budget | Giá trị trước/sau và tài khoản thử |
| `A06` | Controller thử sửa kế hoạch | Bị từ chối hoặc chỉ đọc theo quyền thiết kế | Kết quả thử quyền âm |
| `A07` | Tài khoản ngoài company code 1000 truy cập dữ liệu | Không đọc được dữ liệu ngoài phạm vi được cấp | Kết quả tại lớp cung cấp dữ liệu và giao diện |
| `A08` | Đối chiếu nguồn lúc 08:10 với bản 08:00 | Giải thích được +20 đến sau mốc | Danh sách chênh lệch có nguyên nhân |

Các giá trị “5 dòng” và “190” là kỳ vọng riêng của bộ dữ liệu giả lập, không phải ngưỡng chung để áp dụng cho hệ thống thật.

## 6. Hồ sơ bàn giao phải cho phép người khác tiếp tục sử dụng

Một hồ sơ bàn giao gọn nhưng có ích gồm:

1. **Danh mục đầu ra:** mã R01/P01/D01, đường dẫn đối tượng thực tế khi đã triển khai, chủ sở hữu và trạng thái nghiệm thu.
2. **Từ điển chỉ tiêu:** định nghĩa actual, budget, forecast; đơn vị; quy tắc dấu; cách xử lý hủy/đảo, thiếu dữ liệu và chia cho 0.
3. **Hợp đồng dữ liệu:** grain, khóa, trường thời gian, phạm vi, lịch cập nhật đã thỏa thuận và xử lý thay đổi cấu trúc.
4. **Ma trận quyền:** ai xem, ai sửa, ai chốt; phạm vi tổ chức và phiên bản được áp dụng.
5. **Hồ sơ đối chiếu:** tham số nguồn, bộ lọc, mốc dữ liệu, tổng kiểm soát, khóa các dòng lệch và quyết định xử lý.
6. **Hướng dẫn vận hành:** nhận biết dữ liệu cũ, lần cập nhật lỗi hoặc bản chưa đối chiếu; người nhận sự cố và quy tắc phát hành lại.

Đường truy nguồn không bắt buộc người dùng được mở mọi chứng từ. Nếu họ không có quyền đọc chi tiết, cần cơ chế yêu cầu người có thẩm quyền kiểm tra; không mở rộng quyền chỉ để thuận tiện giải thích một số tổng.

Tách rõ ba phát biểu:

- **Đã xây dựng:** đối tượng tồn tại và chạy được trong phạm vi thử.
- **Đã kiểm chứng:** các phép đối chiếu, kiểm thử quyền và ngoại lệ đã có kết quả.
- **Đã bàn giao:** chủ sở hữu chấp nhận kết quả và đội nhận biết cách vận hành.

Không dùng một email “đã nhận link” làm bằng chứng rằng công thức, quyền và vận hành đều đã được chấp nhận.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong bài toán SAP | Cách sửa |
|---|---|---|
| Gọi mọi đầu ra là dashboard | Quên mô hình planning, quyền nhập hoặc dữ liệu dùng chung | Tách R/P/D và ghi nghĩa vụ bàn giao riêng |
| Chốt công cụ trước khi chốt câu hỏi | Đầu ra có nhiều chức năng nhưng không phục vụ quyết định cần thiết | Chốt người dùng, chỉ tiêu, grain và mốc trước |
| Chỉ kiểm số tổng | Không phát hiện việc lộ dữ liệu, nhân budget hoặc sai một nhóm được bù bởi nhóm khác | Đối chiếu tổng lẫn phân nhóm/khóa và thử quyền |
| Gọi actual 08:00 là số nguồn hiện tại | Người dùng tưởng chênh lệch do hệ thống mất dữ liệu | Hiển thị mốc chụp, độ mới và tình trạng bản số liệu |
| Đồng nhất budget với forecast | Ghi đè bản đã duyệt hoặc so sai phiên bản | Định danh phiên bản, quyền sửa và quy tắc chốt |
| Coi view tự xây là data product tiêu chuẩn đã sẵn sàng | Hứa sai khả năng kích hoạt, chia sẻ hoặc vận hành | Phân biệt hợp đồng tự xây với đối tượng SAP; xác minh điều kiện thực tế |

## Bài thực hành

### Bài 1 — Phân rã yêu cầu

Nhận yêu cầu: “Ban điều hành xem doanh thu tháng 11, các vùng cập nhật forecast tháng 12 và đội dữ liệu muốn tái sử dụng actual cho một ứng dụng khác.” Hãy lập ít nhất ba dòng danh mục bàn giao. Mỗi dòng ghi loại đầu ra, người dùng, grain dự kiến và bằng chứng nghiệm thu. Đánh dấu thuộc tính nào cần hỏi thêm, không tự gộp actual tháng 11 với forecast tháng 12 thành một chênh lệch.

### Bài 2 — Kiểm tra phép đối chiếu

Một ca đối chiếu độc lập có cùng kỳ, company code và kênh; đơn vị là triệu VND. Trước 08:00 ngày 01/12/2026, UTC+07:00, năm dòng đã sẵn có mang số tiền có dấu lần lượt là +120, +80, -10, +50, -50; cặp +50/-50 là chứng từ ban đầu và chứng từ đảo, đều phải giữ. Dòng INV004 có +20 chỉ sẵn có lúc 08:05. Bản báo cáo khóa ở mốc 08:00, còn tập nguồn được kiểm tra lúc 08:10 chứa đủ sáu dòng. Tính actual của hai tập và lập một dòng giải thích chênh lệch gồm khóa dòng, số tiền và nguyên nhân. Nêu vì sao dữ liệu thời điểm sau không đủ để kết luận bản 08:00 bị lỗi.

### Bài 3 — Tìm lỗi grain

Một bảng kết quả chứa năm dòng actual của bản 08:00. Mỗi dòng có thêm cột budget bằng 220, và visual đang cộng cả hai cột. Tính budget sai đang hiển thị, nêu grain đúng của budget và mô tả yêu cầu sửa mà không buộc chọn một công cụ cụ thể.

### Bài 4 — Hoàn thiện điều kiện nghiệm thu

Nhóm dự án ghi “R01 tải được và số tổng bằng 190 nên đạt”. Hãy bổ sung các kiểm tra còn thiếu về phiên bản, đơn vị/mốc dữ liệu, quyền, cặp đảo và hồ sơ vận hành. Nêu một trường hợp số tổng đúng nhưng phải từ chối bàn giao.

## Câu hỏi tự kiểm tra

1. Một bảng chỉ đọc có actual và budget có đủ chứng minh đã bàn giao chức năng planning không? Vì sao?
2. Vì sao không nên dùng số chứng từ đơn lẻ làm khóa duy nhất nếu dữ liệu hợp nhất nhiều hệ thống SAP?
3. Nếu budget bằng 0, quy tắc tỷ lệ hoàn thành của tình huống yêu cầu hiển thị gì?
4. Khác biệt giữa “đã kiểm chứng” và “đã bàn giao” là gì?
5. Một view actual đã chạy truy vấn thành công có đủ để gọi là sản phẩm dữ liệu đã bàn giao không? Cần bổ sung những cam kết nào để ứng dụng khác sử dụng lâu dài?

## Đáp án gợi ý

<details>
<summary>Đáp án gợi ý cho bài thực hành và câu hỏi tự kiểm tra</summary>

### Bài thực hành

**Bài 1:** Có thể tách báo cáo actual tháng 11 cho ban điều hành; đầu ra forecast tháng 12 cho planner; sản phẩm actual có hợp đồng sử dụng cho ứng dụng khác. Grain actual có thể là dòng chứng từ, forecast là vùng × tháng × phiên bản, báo cáo là một mức tổng hợp đã thống nhất. Cần hỏi thêm công ty/vùng, loại doanh thu, tiền tệ, mốc dữ liệu, chủ sở hữu và quy tắc duyệt. Chỉ so actual và plan khi kỳ và định nghĩa đủ tương thích.

**Bài 2:** Bản 08:00 là 190; tập nguồn 08:10 là 210; chênh 20 do INV004 sẵn có sau mốc. Cần so cùng kỳ, quy tắc dấu và mốc thời gian, đồng thời kiểm tra việc loại/giữ dòng; khác mốc chưa phải bằng chứng pipeline lỗi.

**Bài 3:** Budget sai là 5 × 220 = 1.100. Budget đúng ở mức phiên bản × tháng × company code × kênh. Yêu cầu mô hình so sánh tổng hợp actual đúng grain và không nhân budget khi liên kết với chi tiết; kết quả kỳ vọng là actual 190, budget 220, chênh -30.

**Bài 4:** Kiểm tra budget đúng phiên bản và không bị sửa; đơn vị triệu VND, kỳ 11/2026, mốc 08:00 UTC+07:00 hiển thị rõ; quyền xem/nhập có thử âm; cặp +50/-50 giữ nguyên ý nghĩa; có chủ sở hữu và quy trình xử lý dữ liệu đến muộn. Ví dụ phải từ chối: tổng vẫn là 190 nhưng tài khoản không được cấp quyền company code 1000 có thể đọc chi tiết chứng từ của công ty này.

### Câu hỏi tự kiểm tra

**Câu 1:** Không. Nó chứng minh khả năng đọc dữ liệu, chưa chứng minh nhập/lưu, phiên bản, phạm vi quyền, khóa và chốt kế hoạch.

**Câu 2:** Số có thể trùng giữa ngữ cảnh nguồn, năm tài chính hoặc company code; cần khóa phù hợp đối tượng và landscape, bao gồm dòng nếu grain là dòng chứng từ.

**Câu 3:** “Không áp dụng” cho tỷ lệ theo quy tắc bài tập; vẫn hiển thị actual, budget và chênh lệch, không tự trả 0%.

**Câu 4:** Kiểm chứng là có bằng chứng kết quả đúng theo tiêu chí; bàn giao còn cần người có trách nhiệm chấp nhận và đội tiếp nhận đủ thông tin để sử dụng/vận hành.

**Câu 5:** Chưa đủ. Cần hợp đồng mô tả nghĩa chỉ tiêu, grain/khóa, phạm vi và quyền dùng, lịch cập nhật, kiểm tra chất lượng, chủ sở hữu cùng quy tắc xử lý thay đổi hoặc lỗi. Truy vấn chạy được mới chứng minh một thao tác kỹ thuật, chưa bảo đảm bên tiêu thụ hiểu đúng và tiếp tục dùng được; cũng không tự biến view thành data product được quản trị trong SAP Business Data Cloud.

</details>

## Checklist nghiệm thu danh mục bàn giao

- [ ] Mỗi đầu ra có mã và loại rõ ràng, không chỉ gọi chung là dashboard.
- [ ] Người dùng, quyết định và người chấp nhận đã được xác định.
- [ ] Chỉ tiêu, dấu, đơn vị, grain và phạm vi tổ chức đã được ghi lại.
- [ ] Actual, budget và forecast có kỳ, phiên bản và mốc dữ liệu rõ ràng.
- [ ] Phép so actual với budget không nhân budget theo số dòng chứng từ; ví dụ cho đúng 190 và 220.
- [ ] Quy tắc giữ/loại chứng từ đảo bảo toàn số ròng và dấu vết; cặp +50/-50 không bị mất một phía.
- [ ] Tỷ lệ khi plan bằng 0 hoặc âm có quy tắc được duyệt và đã có kết quả kiểm thử, không tự trả 0%.
- [ ] Có phương án chứng minh số tổng bằng dữ liệu chi tiết trong phạm vi quyền.
- [ ] Đã thử tài khoản được phép và không được phép: đúng phạm vi đọc, đúng phiên bản được nhập, không sửa budget đã duyệt.
- [ ] Có người nhận vận hành và quy tắc xử lý dữ liệu đến muộn hoặc lỗi cập nhật.

## Tổng kết

Danh mục bàn giao tốt phải chỉ ra **người dùng nhận gì, số liệu có nghĩa gì, ai được làm gì và chứng minh đúng bằng cách nào**. Công cụ SAP sẽ được chọn để đáp ứng hợp đồng đó, không thay thế hợp đồng đó.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chính thức của SAP để kiểm tra các khả năng sản phẩm đã nhắc trong bài. Khi triển khai phải chọn tài liệu đúng phiên bản, kiểu kết nối và tenant; bài học không xác nhận hệ thống cụ thể đã có license hoặc bật các khả năng này.

1. [SAP Analytics Cloud — Learn About Planning Model Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bc9f0eb2da1848dd9d3925ec29337e9f.html): bối cảnh dữ liệu trong planning model.
2. [SAP Analytics Cloud — Get Started with Data Actions for Planning](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/LATEST/en-US/2850221adef14958a4554ad2860ff412.html): thao tác thay đổi dữ liệu kế hoạch có cấu trúc.
3. [SAP Business Data Cloud — Working with Data Products](https://help.sap.com/docs/SAP_BUSINESS_DATA_CLOUD/f7acf8c9dad54e99b5ce5ebc633ed8e1/fcf9975b49ea4adeb837e4be16116175.html): data product trong ngữ cảnh SAP Business Data Cloud.
4. [SAP Analytics Cloud — Configuring Data Locking](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e07d46e950794d5a928a9b16d1394de6.html): khóa dữ liệu trong quy trình planning.

