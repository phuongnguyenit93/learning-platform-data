# Thực hành lập bảng tiền theo ngày và giải thích chênh lệch giữa dự kiến với thực thu chi

## 1. Kết quả thực hành cần tạo được

Một bảng tiền theo ngày phải trả lời được ba câu hỏi:

- Đầu ngày có bao nhiêu, trong ngày thu/chi bao nhiêu và cuối ngày còn bao nhiêu?
- Kết quả thực tế khác bản dự kiến đã chốt bao nhiêu, ở ngày nào?
- Chênh lệch đến từ việc dời ngày, thay đổi số tiền, phát sinh ngoài dự kiến hay dữ liệu/bộ lọc chưa thống nhất?

Chỉ viết “khách hàng trả chậm” hoặc “chi phí cao hơn dự kiến” chưa đủ. Người làm SAP Functional cần nối kết luận với chứng từ, reference dòng ngân hàng, ngày dự kiến tại thời điểm lập kế hoạch và ngày giá trị thực tế.

Bài thực hành tạo ba bảng liên kết: bảng dòng tiền chi tiết, bảng tổng hợp theo ngày và bảng giải thích chênh lệch theo khoản. Các bảng được trình bày ngay trong bài để có thể tự tính lại; không cần một file Excel có sẵn.

Phạm vi là cash positioning và so sánh forecast với actual trên SAP S/4HANA, liên quan FI, dữ liệu ngân hàng, One Exposure from Operations và các nguồn forecast đã tích hợp. Các mã company code, account và số tiền trong bài là giả định, không phải chỉ dẫn thực hiện giao dịch tài chính.

Kết quả forecast là một kịch bản dựa trên thông tin tại thời điểm chốt. Nó không phải xác nhận ngân hàng về tiền khả dụng ở một ngày tương lai và cũng không phải báo cáo doanh thu/lợi nhuận.

## 2. Chốt một bản dự báo có thể kiểm chứng

### 2.1. Tách bản dự kiến gốc, actual và bản cập nhật

Cần giữ ba khái niệm:

| Bộ dữ liệu | Mục đích | Có được sửa theo thông tin mới không? |
|---|---|---|
| Dự kiến gốc — baseline | Đánh giá những gì đã dự báo trước kỳ | Giữ nguyên để so sánh; ghi nhận hiệu chỉnh dữ liệu nếu có bằng chứng riêng |
| Actual | Ghi nhận thực thu/chi theo nguồn, ngày và cutoff đã chọn | Cập nhật khi nguồn thực tế đến hoặc được điều chỉnh đúng quy trình |
| Forecast hiện hành | Lập vị thế cho phần thời gian còn lại | Được cập nhật theo thông tin mới, giữ version và thời điểm |

Nếu sửa bản dự kiến cũ thành đúng ngày actual sau khi tiền đã về, báo cáo sẽ mất khả năng đo sai lệch thời điểm. Đây là thay đổi baseline, không phải cải thiện độ chính xác của dự báo đã lập.

Ngược lại, không giữ forecast hiện hành sai chỉ để bảo toàn baseline. Cần giữ baseline lịch sử, đồng thời cập nhật bản điều hành theo bằng chứng mới.

### 2.2. Snapshot trong SAP và giới hạn lịch sử

SAP cung cấp [Cash Flow Comparison - By Timestamp, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/f1e7076b27e54f00a7f757cadbd8ee77.html) để so các snapshot và forecast với actual. Chức năng xem forecast quá khứ cần snapshot được bật theo cấu hình.

Không giả định một hệ thống chưa lưu lịch sử đầy đủ có thể dựng chính xác mọi dự báo cũ chỉ bằng cách nhập một ngày quá khứ. Nếu không có snapshot phù hợp, dùng bản trích xuất hoặc nguồn lịch sử đã được lưu và xác nhận; ghi rõ giới hạn bằng chứng.

Thời điểm chốt phải gồm ngày, giờ và múi giờ. Hai bản cùng tên “dự báo tuần” nhưng một bản lập trước và một bản lập sau khi có cam kết thanh toán mới là hai bộ thông tin khác nhau.

### 2.3. Chốt phạm vi trước khi tính chênh

| Tham số | Điều phải thống nhất |
|---|---|
| Pháp nhân | Company code hoặc phạm vi nhóm; không đổi giữa baseline và actual |
| Tài khoản ngân hàng | Cùng tập bank accounts; nếu gộp, nêu cách xử lý chuyển nội bộ |
| Currency | Cùng account/transaction currency hoặc có quy tắc quy đổi rõ |
| Đơn vị | VND, triệu VND hoặc đơn vị khác; không trộn |
| Khoảng ngày | Ngày đầu, ngày cuối và có bao gồm hai đầu không |
| Cơ sở ngày | Value date, posting date hoặc booking date; dùng nhất quán với câu hỏi |
| Loại số dư nền | Booked, value date, available hoặc số kế toán; ghi rõ nguồn |
| Forecast scope | Nguồn, certainty, memo, optional, overdue và phần được chọn |
| Actual cutoff | Đã nhận đủ nguồn đến mốc nào, còn giao dịch chưa xử lý không |
| View | Balance hay delta; opening hay closing |
| Profile/calendar | Cách dịch ngày nghỉ, kỳ báo cáo, hierarchy và bộ lọc |

Một phép so forecast theo value date với actual theo posting date có thể tạo chênh thời gian chỉ do cơ sở dữ liệu. Trước khi giải thích khách hàng hoặc nhà cung cấp gây chậm, đồng bộ cách chọn ngày.

## 3. Thiết kế bảng tiền chi tiết trước bảng tổng hợp

### 3.1. Các trường tối thiểu

| Trường | Ví dụ | Công dụng |
|---|---|---|
| Business reference | Thu KH-A, invoice/payment reference | Nối cùng nghĩa vụ giữa dự báo và actual |
| Source/document key | Company code, năm, document/item hoặc nguồn khác | Truy nguyên và tránh ghép nhầm |
| Loại bản ghi | Baseline, actual hoặc forecast cập nhật | Không trộn các lớp dữ liệu |
| Ngày | Expected/value date phù hợp | Gom vào ngày đúng |
| Amount có dấu | +300 thu, −200 chi | Tính net không đảo dấu hai lần |
| Currency và đơn vị | VND, triệu VND | Bảo đảm so cùng cơ sở |
| Bank account | A | Kiểm đúng nơi có tiền |
| Liquidity item | Thu khách hàng, trả vật liệu | Phân tích mục đích |
| Certainty/trạng thái | Phải thu, cash in transit, actual | Nhận diện giai đoạn |
| Timestamp/version | Mốc chốt baseline hoặc actual cutoff | Bằng chứng thông tin tại thời điểm lập |
| Ghi chú matching | Partial, gộp, dời ngày, phát sinh mới | Giải thích chênh lệch |

Không ghép hai dòng chỉ bằng amount. Một khoản thu khách hàng 100 và một khoản nhận vay 100 là hai nghiệp vụ khác nhau. Một hóa đơn 300 được thu hai đợt 200/100 vẫn là một nhóm nghĩa vụ cần nối theo phần giá trị.

### 3.2. Quy ước dấu

Trong bảng chi tiết, thu dương và chi âm. Trong bảng tổng hợp để dễ đọc, cột “Chi” trình bày trị tuyệt đối dương:

~~~
Thu ngày d = Tổng các amount dương của ngày d
Chi ngày d = Trị tuyệt đối tổng các amount âm của ngày d
Net ngày d = Thu ngày d − Chi ngày d
~~~

Nếu dữ liệu xuất đã có dấu âm cho chi, không trừ thêm dấu âm lần nữa. Ví dụ amount −200 đóng góp −200 vào net; nó không làm tiền tăng +200.

Khi dùng spreadsheet, có thể tổng hợp theo ngày và loại bản ghi bằng SUMIFS, PivotTable hoặc chức năng tương đương. Điều quan trọng là điều kiện chọn đúng lớp baseline/actual và không cộng các subtotal của file xuất.

### 3.3. Opening, net và closing

Với từng bộ dữ liệu được tính riêng:

~~~
Closing(d) = Opening(d) + Thu(d) − Chi(d)
Opening(d+1) = Closing(d)
~~~

Baseline và actual có hai chuỗi số dư độc lập. Không lấy actual closing hôm nay làm opening của baseline ngày mai khi mục tiêu là so với dự báo gốc, vì sẽ xóa một phần sai lệch lũy kế.

Khi lập forecast hiện hành, dùng số dư actual mới nhất làm nền rồi cộng phần tương lai còn hiệu lực. Đây là một bảng khác, không ghi đè chuỗi baseline lịch sử.

### 3.4. Ngày không có giao dịch cũng cần hiện

Nếu một ngày có Thu = 0 và Chi = 0, closing bằng opening. Giữ dòng ngày đó giúp thấy thời gian tồn tiền, ngày đáo hạn hoặc kỳ nghỉ.

Không bỏ ngày không phát sinh rồi ngầm coi hai giao dịch cách nhau nhiều ngày là cùng một chu kỳ. Với lịch làm việc, ghi rõ đang dùng ngày lịch hay ngày làm việc và quy tắc chuyển ngày.

SAP mô tả các tùy chọn calendar, overdue, balance/delta trong [Define Cash Position Profiles, S/4HANA 2025 FPS01](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/14818f57547d4dd8b32302379c2df348.html). Cách hiển thị phải được kiểm ở profile/release thực tế, không chỉ dựa vào tên báo cáo.

## 4. Lấy và kiểm dữ liệu từ SAP

### 4.1. Forecast và actual cần nguồn phù hợp

Cash Flow Analyzer tổng hợp cash positions, liquidity forecasts và actual flows từ One Exposure theo phạm vi tích hợp. SAP nêu rõ phân biệt nguồn cash position trong ứng dụng với bank-account balances dựa trên sao kê tại [Cash Flow Analyzer, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html).

Dùng đúng app và dữ liệu cho câu hỏi. Một payment run đã posted chưa tự chứng minh ngân hàng đã ghi Nợ; một hóa đơn đến hạn chưa tự chứng minh tiền đã thu.

Với actual ngân hàng, nối statement item, value date, amount và reference; với forecast, giữ nguồn nghiệp vụ và ngày dự kiến tại snapshot. Chỉ dùng certainty hoặc source name mà không kiểm chứng từ có thể làm nhầm giai đoạn.

### 4.2. Kiểm actual đã được xử lý đến đâu

Một sao kê có thể đã import nhưng một số item chưa được hạch toán/clearing hoặc chưa tạo đủ thông tin cho báo cáo cash. Cần phân biệt trạng thái nhập, trạng thái xử lý và dữ liệu được app tiêu thụ.

SAP mô tả các công cụ xem, nhập và xử lý sao kê tại [Bank Statement Processing, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e042e6cb0bae4718ba0e025825f73e88.html).

Nếu chưa nhận đầy đủ dữ liệu đến cuối ngày, ghi actual là sơ bộ. Không điền 0 vào mọi khoảng trống rồi kết luận giao dịch không xảy ra. Số 0 nghĩa là đã xác nhận không phát sinh trong phạm vi, khác với chưa có nguồn.

### 4.3. Từ tổng đến item và chứng từ

Dùng drill-down, chẳng hạn [Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html), để kiểm source, certainty, bank assignment, liquidity item và original document trong phạm vi được cấp quyền.

Các bước kiểm kỹ thuật trước khi tính:

- Tổng tiền và số dòng trong bản xuất nối được với màn hình/nguồn.
- Không lẫn dòng total/subtotal hoặc hai version cùng được tính.
- Có đủ currency, date basis và bank account.
- Dòng forecast đã chuyển thành actual không bị cộng hai lần trong bảng điều hành hiện tại.
- Actual đã nằm trong số dư nền không được cộng lại khi dự báo tương lai.

Bảng so forecast với actual cần giữ hai lớp để đo sai lệch. Bảng vị thế hiện hành cần chọn đúng actual và forecast còn lại. Hai mục tiêu có cách tiêu thụ dữ liệu khác nhau.

## 5. Công thức giải thích chênh lệch

### 5.1. Quy ước Actual trừ Forecast

Bài dùng:

~~~
Chênh net(d) = Actual net(d) − Forecast net(d)

Chênh closing(d) = Actual closing(d) − Forecast closing(d)
~~~

Chênh dương nghĩa là số dư/net actual cao hơn dự kiến theo quy ước có dấu; chênh âm nghĩa là thấp hơn. “Cao hơn” chưa tự đồng nghĩa tốt hơn: có thể do khoản phải trả bị chậm hoặc một nguồn vay chưa giải ngân khiến tình hình khác ở ngày khác.

Với cột Chi trình bày dương:

~~~
Chênh chi(d) = Actual chi(d) − Forecast chi(d)
Chênh net(d) = Chênh thu(d) − Chênh chi(d)
~~~

Actual chi lớn hơn forecast tạo chênh chi dương nhưng ảnh hưởng tiền ròng âm. Phải giữ cách diễn giải nhất quán.

### 5.2. Chênh số dư là lũy kế, không phải một giao dịch mới

~~~
Chênh closing(d)
  = Chênh opening đầu kỳ
    + Tổng chênh net từ đầu kỳ đến d
~~~

Không cộng các chênh closing từng ngày để ra “tổng thiếu tiền cả tuần”. Chúng là các mức lũy kế và có thể chứa cùng ảnh hưởng ở nhiều ngày.

Nếu cần một chỉ tiêu như mức thiếu lớn nhất hoặc trung bình sai lệch, phải đặt tên và công thức riêng. Không gọi tổng các closing balances là số tiền mặt mà doanh nghiệp sở hữu.

### 5.3. Cấu trúc nguyên nhân không chồng lấn

| Nhóm nguyên nhân | Dấu hiệu | Bằng chứng cần có |
|---|---|---|
| Timing trong kỳ | Cùng amount/ nghĩa vụ nhưng chuyển từ ngày này sang ngày khác trong khoảng | Reference và hai ngày |
| Timing ra ngoài kỳ | Forecast nằm trong kỳ, actual ở sau kỳ hoặc chưa có đến cutoff | Ngày mới/cam kết và trạng thái chưa thực hiện |
| Amount | Ngày/nhóm nghĩa vụ đã nối, số cuối cùng khác dự kiến | Chứng từ quyết toán, giá trị hợp lệ |
| Ngoài dự kiến | Actual có thật nhưng không có trong baseline | Nghiệp vụ phát sinh, thời điểm biết thông tin |
| Khác opening/phạm vi | Nền, tài khoản, nguồn hoặc bộ lọc khác | Tham số và cầu nối số dư |
| FX/quy đổi | Số lượng ngoại tệ và tỷ giá thay đổi | Currency, tỷ giá và cơ sở quy đổi |
| Dữ liệu sai/thiếu/trùng | Chưa import, chưa update, duplicate hoặc sai dấu | Log và khóa nguồn |

Một khoản có thể vừa dời ngày vừa đổi amount; khi đó chia thành các hiệu ứng có công thức, không gán toàn bộ amount vào hai nhóm rồi cộng hai lần.

## 6. Ca thực hành chính: lập bảng tiền cho năm ngày

### 6.1. Phạm vi và giả định

Company code T100 theo dõi một tài khoản ngân hàng A bằng VND. Đơn vị triệu VND. Kỳ phân tích gồm ngày 07–11/12/2026, bao gồm cả hai đầu.

Baseline được chốt lúc 18:00 ngày 06/12/2026 theo giờ địa phương của hệ thống thực hành. Actual được chốt sau khi đã xác minh đầy đủ các nguồn của năm ngày. Không có giao dịch bị thiếu, trùng hoặc chưa rõ trạng thái trong dữ kiện.

Số dư đầu ngày 07/12 của cả baseline và actual là 500. Trong ca này, tất cả actual dùng ngày giá trị đã xác nhận. Không có khác biệt booked/value-date balance, khoản giữ tiền, overdraft, thuế hoặc tỷ giá ngoài các khoản ghi rõ.

Các khoản dự kiến là các nhóm nghĩa vụ độc lập. Chứng từ đã được đối chiếu để nối đúng partial receipts và các payment bị dời ngày; không matching chỉ bằng amount.

### 6.2. Dữ liệu baseline đã chốt

| Reference | Nội dung | Ngày dự kiến | Thu | Chi |
|---|---|---|---:|---:|
| C-A | Thu khách hàng A | 07/12 | 300 | 0 |
| S-X | Trả supplier X | 07/12 | 0 | 200 |
| S-Y | Trả supplier Y | 08/12 | 0 | 150 |
| PAY | Chi lương | 08/12 | 0 | 120 |
| C-B | Thu khách hàng B | 09/12 | 250 | 0 |
| TAX | Nộp khoản thuế theo kế hoạch | 09/12 | 0 | 100 |
| EQP | Chi mua thiết bị | 10/12 | 0 | 300 |
| LOAN | Nhận khoản vay theo kế hoạch | 10/12 | 200 | 0 |
| C-C | Thu khách hàng C | 11/12 | 180 | 0 |
| INT | Trả lãi | 11/12 | 0 | 20 |
| Tổng | | | 930 | 890 |

Mã PAY, TAX, EQP chỉ là reference học tập. Các khoản trên chưa phải bút toán để nhập trực tiếp. Hệ thống thực tế cần document keys và nguồn tương ứng.

### 6.3. Bảng tiền dự kiến theo ngày

| Ngày | Opening dự kiến | Thu dự kiến | Chi dự kiến | Net dự kiến | Closing dự kiến |
|---|---:|---:|---:|---:|---:|
| 07/12 | 500 | 300 | 200 | +100 | 600 |
| 08/12 | 600 | 0 | 270 | −270 | 330 |
| 09/12 | 330 | 250 | 100 | +150 | 480 |
| 10/12 | 480 | 200 | 300 | −100 | 380 |
| 11/12 | 380 | 180 | 20 | +160 | 540 |
| Tổng biến động | Không cộng cột opening | 930 | 890 | +40 | Closing cuối kỳ: 540 |

Kiểm tra:

~~~
500 đầu kỳ + 930 thu − 890 chi = 540 cuối kỳ
~~~

Closing nhỏ nhất trong năm ngày dự kiến là 330 vào 08/12. Đây là mức cuối ngày, chưa nói số dư thấp nhất trong ngày vì đề không có trình tự giờ thu/chi.

Không cộng 600 + 330 + 480 + 380 + 540 để gọi là tổng tiền dự kiến. Mỗi số là một ảnh số dư ở ngày khác nhau.

### 6.4. Dữ liệu actual và bằng chứng nghiệp vụ

| Reference | Actual date | Thu | Chi | Kết quả đã xác minh |
|---|---|---:|---:|---|
| C-A, đợt 1 | 07/12 | 200 | 0 | Cùng khoản C-A, còn 100 đến ngày sau |
| S-X | 07/12 | 0 | 200 | Đúng ngày và amount |
| FEE | 07/12 | 0 | 2 | Phí ngân hàng, ngoài baseline |
| C-A, đợt 2 | 08/12 | 100 | 0 | Hoàn tất C-A 300 |
| PAY | 08/12 | 0 | 118 | Payroll quyết toán đủ, không còn nợ 2 |
| S-Y | 09/12 | 0 | 150 | Dời từ 08/12 sang 09/12 |
| C-B | 09/12 | 240 | 0 | Giá trị cuối được xác nhận, không còn phải thu 10 |
| TAX | 09/12 | 0 | 100 | Đúng ngày và amount |
| EQP | 10/12 | 0 | 320 | Khoản cuối hợp lệ 320, cao hơn ước tính 20 |
| C-C | 11/12 | 180 | 0 | Đúng ngày và amount |
| INT | 11/12 | 0 | 22 | Lãi cuối hợp lệ 22, cao hơn dự kiến 2 |
| REPAIR | 11/12 | 0 | 30 | Chi sửa chữa phát sinh sau khi chốt baseline |
| LOAN | Chưa có trong kỳ | 0 | 0 | Xác nhận dời ngày nhận sang 14/12 |

Đối với LOAN, số actual bằng 0 trong kỳ đã được xác minh từ nguồn; đây không phải dữ liệu chưa nhận được. Khoản dự kiến 200 không bị hủy, nhưng nằm ngoài kỳ 07–11/12 theo thông tin cập nhật.

C-B 240 là giá trị cuối được xác nhận, không phải một partial receipt của khoản 250 còn dư 10. PAY 118 cũng đã hoàn tất. Hai dữ kiện này quyết định không giữ thêm forecast 10 hoặc 2 sau kỳ.

### 6.5. Bảng tiền actual theo ngày

| Ngày | Opening actual | Thu actual | Chi actual | Net actual | Closing actual |
|---|---:|---:|---:|---:|---:|
| 07/12 | 500 | 200 | 202 | −2 | 498 |
| 08/12 | 498 | 100 | 118 | −18 | 480 |
| 09/12 | 480 | 240 | 250 | −10 | 470 |
| 10/12 | 470 | 0 | 320 | −320 | 150 |
| 11/12 | 150 | 180 | 52 | +128 | 278 |
| Tổng biến động | Không cộng cột opening | 720 | 942 | −222 | Closing cuối kỳ: 278 |

Kiểm chi ngày 09/12 là 150 của S-Y + 100 của TAX = 250. Chi ngày 11/12 là lãi 22 + sửa chữa 30 = 52.

Phép kiểm toàn kỳ:

~~~
500 + 720 − 942 = 278
~~~

Actual thu có 720, không gồm LOAN 200 chưa về trong kỳ. Khoản C-A được cộng hai đợt 200 + 100 = 300, không cộng thêm một dòng actual 300 nữa ở mức tổng nghĩa vụ.

## 7. So từng ngày: chênh net khác chênh closing

### 7.1. Bảng chênh lệch

| Ngày | Chênh thu: A−F | Chênh chi: A−F | Chênh net | Closing forecast | Closing actual | Chênh closing |
|---|---:|---:|---:|---:|---:|---:|
| 07/12 | −100 | +2 | −102 | 600 | 498 | −102 |
| 08/12 | +100 | −152 | +252 | 330 | 480 | +150 |
| 09/12 | −10 | +150 | −160 | 480 | 470 | −10 |
| 10/12 | −200 | +20 | −220 | 380 | 150 | −230 |
| 11/12 | 0 | +32 | −32 | 540 | 278 | −262 |
| Toàn kỳ | −210 | +52 | −262 | 540 cuối kỳ | 278 cuối kỳ | −262 cuối kỳ |

A−F nghĩa là Actual trừ Forecast. Cột Chi dùng số dương nên chênh chi −152 ngày 08/12 nghĩa là actual chi thấp hơn baseline 152; đóng góp vào chênh net là +152.

Kiểm lũy kế:

~~~
07/12: −102
08/12: −102 + 252 = +150
09/12: +150 − 160 = −10
10/12: −10 − 220 = −230
11/12: −230 − 32 = −262
~~~

Không cộng các chênh closing để giải thích cuối kỳ. Chênh cuối −262 chính là tổng chênh net vì opening hai bộ bằng nhau.

### 7.2. Ngày 08/12 tốt hơn dự kiến không đồng nghĩa thu nợ vượt kế hoạch

Closing actual ngày 08/12 cao hơn baseline 150. Nguyên nhân gồm:

- Thu 100 của C-A đến muộn từ ngày 07/12, giúp ngày 08/12 tăng so với dự kiến ngày đó.
- S-Y 150 chưa chi trong ngày 08/12, dời sang ngày 09/12.
- PAY thấp hơn 2 so với ước tính.
- Đồng thời, ngày trước đã có mức thấp hơn −102.

Phân tích riêng net ngày 08/12 là +252; số dư lũy kế chỉ cao hơn +150 vì mang chênh ngày trước sang. Không diễn giải +150 là doanh nghiệp tạo thêm 150 thu nhập hoặc đã cải thiện thu tiền 150.

### 7.3. Ngày 10/12 là điểm thấp cần chú ý

Closing actual thấp nhất là 150 vào 10/12. Baseline ngày đó là 380. Chênh −230 chứa −10 đã tồn từ trước và −220 biến động khác dự kiến trong ngày.

Giả định quản trị của ca học yêu cầu giữ tối thiểu 200 cuối ngày. Khi đó:

~~~
Thiếu so mức giữ cuối ngày 10/12 = 200 − 150 = 50
~~~

Đây là mức thiếu so với ngưỡng nội bộ của ca học, không tự là overdraft hoặc vi phạm điều kiện ngân hàng. Người Functional cần báo đúng mốc, tài khoản và nguyên nhân để nhóm ngân quỹ đánh giá phương án phù hợp.

Bảng cuối ngày chưa chứng minh không có thiếu tiền trong giờ. Để đánh giá intraday cần thứ tự thực tế hoặc lịch dự kiến của từng dòng trong ngày.

## 8. Nối chênh lệch từ từng khoản đến tổng cuối kỳ

### 8.1. Bảng giải thích theo reference

| Reference | Điều khác baseline | Timing trong kỳ | Timing ra ngoài kỳ | Amount | Ngoài dự kiến |
|---|---|---:|---:|---:|---:|
| C-A | 100 dời từ 07 sang 08 | 0 ròng kỳ | 0 | 0 | 0 |
| S-X | Thực hiện đúng | 0 | 0 | 0 | 0 |
| S-Y | 150 dời từ 08 sang 09 | 0 ròng kỳ | 0 | 0 | 0 |
| PAY | 118 thay vì 120, hoàn tất | 0 | 0 | +2 | 0 |
| C-B | Thu cuối 240 thay vì 250 | 0 | 0 | −10 | 0 |
| TAX | Thực hiện đúng | 0 | 0 | 0 | 0 |
| EQP | Chi 320 thay vì 300 | 0 | 0 | −20 | 0 |
| LOAN | 200 dời từ 10 sang 14 | 0 | −200 | 0 | 0 |
| C-C | Thực hiện đúng | 0 | 0 | 0 | 0 |
| INT | Chi 22 thay vì 20 | 0 | 0 | −2 | 0 |
| FEE | Phí chưa có trong baseline | 0 | 0 | 0 | −2 |
| REPAIR | Sửa chữa phát sinh sau chốt | 0 | 0 | 0 | −30 |
| Tổng | | 0 ròng kỳ | −200 | −30 | −32 |

Các cột là **đóng góp có dấu vào chênh net**, không phải trị tuyệt đối amount. PAY chi ít hơn tạo +2; EQP chi thêm tạo −20.

“Timing trong kỳ = 0 ròng” không có nghĩa không ảnh hưởng ngày. Nó nghĩa ảnh hưởng âm và dương triệt tiêu trong toàn kỳ đã chọn.

### 8.2. Hiệu ứng timing trong từng ngày

| Khoản | 07/12 | 08/12 | 09/12 | 10/12 | 11/12 | Ròng kỳ |
|---|---:|---:|---:|---:|---:|---:|
| C-A thu 100 chậm một ngày | −100 | +100 | 0 | 0 | 0 | 0 |
| S-Y chi 150 chậm một ngày | 0 | +150 | −150 | 0 | 0 | 0 |
| LOAN chưa về trong kỳ | 0 | 0 | 0 | −200 | 0 | −200 |
| Tổng timing | −100 | +250 | −150 | −200 | 0 | −200 |

Chậm thu làm giảm tiền ở ngày dự kiến và tăng ở ngày thực thu. Chậm chi làm tăng tiền ở ngày lẽ ra phải chi và giảm ở ngày thực chi.

Khoản vay LOAN chỉ có −200 trong kỳ so sánh, vì +200 actual dự kiến mới nằm ở 14/12. Khi mở rộng kỳ và tiền thực sự về 14/12, cần dùng actual mới để kiểm ảnh hưởng timing; không tự cộng nó vào tuần cũ.

### 8.3. Cầu nối đủ theo ngày và nhóm nguyên nhân

| Ngày | Timing | Amount | Ngoài dự kiến | Tổng đóng góp = chênh net |
|---|---:|---:|---:|---:|
| 07/12 | −100 | 0 | −2 | −102 |
| 08/12 | +250 | +2 | 0 | +252 |
| 09/12 | −150 | −10 | 0 | −160 |
| 10/12 | −200 | −20 | 0 | −220 |
| 11/12 | 0 | −2 | −30 | −32 |
| Tổng | −200 | −30 | −32 | −262 |

Cầu nối số dư:

~~~
Closing baseline                           540
Timing ra ngoài kỳ                        −200
Thay đổi amount ròng                       −30
Phát sinh ngoài dự kiến                    −32
Closing actual                             278
~~~

Không cộng thêm −102, +252, −160, −220, −32 vào cầu nối trên lần nữa; chúng là cách nhìn theo ngày của cùng tổng nguyên nhân.

### 8.4. Phân biệt chưa đúng dự báo với đã mất tiền

LOAN −200 là chưa nhận trong kỳ so với baseline, không phải mất 200 đã có ở ngân hàng. C-A dời 100 trong kỳ không làm tổng thu C-A giảm. C-B −10 là thay đổi giá trị cuối theo dữ kiện; không tự tạo phải thu 10 chỉ để làm đủ dự báo ban đầu.

FEE/REPAIR có actual hợp lệ dù không nằm trong baseline. Không xóa chúng khỏi bảng actual để báo cáo “gần dự kiến” hơn. Cần giải thích khi nào thông tin phát sinh và cách phản ánh cho forecast sau.

## 9. Cập nhật forecast điều hành mà vẫn giữ baseline để đánh giá

Sau 11/12, actual closing là 278. Nếu cập nhật cho những ngày sau, dùng 278 làm nền tại mốc đó và chỉ cộng các flows tương lai còn hiệu lực.

Trong dữ kiện, LOAN 200 được chuyển kỳ vọng sang 14/12. Nếu giả định không có flow khác và điều kiện khoản vay vẫn đúng:

~~~
278 nền sau actual + 200 dự kiến nhận 14/12 = 478 dự tính
~~~

478 chưa là actual ngày 14/12. Nếu sau đó lịch nhận thay đổi tiếp, giữ version mới và căn cứ; không sửa baseline 06/12 để xóa dấu vết dự kiến nhận ngày 10/12.

Không giữ đồng thời forecast LOAN +200 ngày 10 và +200 ngày 14 trong cùng bản điều hành như hai khoản vay. Ngày 10 có thể vẫn hiện trong baseline lịch sử hoặc phân tích overdue, nhưng cách tính hiện hành phải tránh cộng đôi.

Khi forecast chuyển thành actual, cash flow reconciliation và cơ chế cập nhật nguồn hỗ trợ loại các dự báo đã được xác nhận trong phạm vi triển khai. Xem [Reconcile Cash Flows, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/eb100328e8464540b2616356eec2f62f.html). Quy trình này không thay thế việc giữ baseline cho phân tích accuracy.

## 10. Đọc tỷ lệ sai lệch mà không làm mất ý nghĩa

### 10.1. Đừng chia cho một net quá nhỏ

Trong ca chính, net forecast chỉ +40, còn chênh net là −262. Tỷ lệ −262/40 = −655% đúng về phép chia nhưng không mô tả tốt chất lượng từng nguồn thu/chi vì mẫu số net đã triệt tiêu phần lớn gross flows.

Các chỉ tiêu rõ hơn trong ca này:

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Thu thấp hơn baseline | (720 − 930) / 930 | Khoảng −22,58% |
| Chi cao hơn baseline | (942 − 890) / 890 | Khoảng +5,84% |
| Chênh số dư cuối bằng tiền | 278 − 540 | −262 triệu |
| Mức closing actual thấp nhất | Min các closing actual | 150 triệu |

Tỷ lệ thu thấp hơn gồm cả LOAN dời kỳ; không dùng nó làm tỷ lệ thu nợ khách hàng kém hơn 22,58%. Nếu đánh giá riêng khách hàng, phải loại nhận vay khỏi mẫu số và tử số.

### 10.2. Sai lệch thời điểm có thể lớn dù tổng kỳ khớp

C-A thu đủ 300 nhưng có 100 chậm một ngày. Nếu chỉ đo tổng amount tuần, khoản này khớp; nếu đo thanh khoản từng ngày, nó góp phần làm ngày 07/12 thấp hơn 100.

Tương tự, S-Y đúng amount nhưng chi chậm làm tiền ngày 08/12 cao hơn kế hoạch. Không gọi đó là tiết kiệm chi phí 150.

Có thể theo dõi mức chênh cuối ngày lớn nhất, số ngày dưới ngưỡng hoặc tỷ lệ amount thu đúng hạn theo định nghĩa được thống nhất. Bài không đặt một công thức “accuracy” chung cho mọi doanh nghiệp.

### 10.3. Bảo vệ tính so sánh

Mọi chỉ tiêu cần ghi forecast version, horizon, currency, mức chi tiết và cách xử lý khoản chưa actual đến cutoff. Khi denominator bằng 0, không ghi tỷ lệ vô hạn rồi xếp hạng; trình bày amount chênh và nhãn phát sinh ngoài dự kiến.

Không dùng thay đổi khoản mục hoặc tỷ giá hiển thị để cải thiện tỷ lệ trên giấy. Trước tiên tách nguyên nhân kinh tế với nguyên nhân đo lường.

## 11. Quy trình thực hành trên SAP từ dữ liệu đến kết luận

### Bước 1 — Ghi phiếu phạm vi của lần so sánh

Ghi company code, bank accounts, currency, kỳ, date basis, baseline timestamp, actual cutoff và loại số dư nền. Lưu tên app/report, variant và profile nếu dùng.

Đặt tên hai bộ dữ liệu đủ rõ, ví dụ “Forecast tại 06/12 18:00 cho 07–11/12” và “Actual 07–11/12 đã kiểm đến cutoff”. Không đặt tên cả hai là “cash report tuần” rồi dựa vào trí nhớ.

### Bước 2 — Lấy baseline đúng thời điểm

Nếu có snapshot phù hợp, dùng chức năng hỗ trợ. Nếu không có, lấy bản lịch sử đã lưu và xác nhận tính đầy đủ; ghi đây là nguồn baseline thay thế.

Không trộn các dòng forecast lấy ở nhiều thời điểm khác nhau mà không ghi version. Một khoản được cập nhật sau 08/12 không được chèn vào baseline 06/12 chỉ vì đó là thông tin mới nhất.

Ứng dụng [Cash Flow Comparison - By Date Range, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/5770c5059c954d9e8efb2261f3a16e40.html) hỗ trợ so actual–forecast hoặc các bản forecast trong khoảng ngày. Cần kiểm khả năng snapshot và quyền/app của release thực tế.

### Bước 3 — Lấy actual đúng nguồn và độ đầy đủ

Kiểm dòng ngân hàng, chứng từ liên quan, ngày và số tiền. Tách payment đã hạch toán nhưng chưa được ngân hàng thực hiện khỏi actual ngân hàng nếu đó là mục tiêu phân tích.

Khi một khoản chưa thấy, kiểm cả nguồn chưa nhập/chưa xử lý, không chỉ tìm trong báo cáo tổng. Nếu còn dữ liệu pending, gắn nhãn actual sơ bộ và giữ danh sách khoản chưa rõ.

Actual completeness là điều kiện cho kết luận về độ chính xác dự báo. Không chấm một khoản forecast là “không xảy ra” nếu thực tế chỉ chưa nhận sao kê.

### Bước 4 — Chuẩn hóa dấu, ngày và đơn vị

Giữ nguyên cột nguồn và thêm cột phân tích đã chuẩn hóa. Đối chiếu một khoản thu và một khoản chi mẫu để chắc chắn dấu đúng.

Kiểm unit scaling: 1.000.000 VND phải là 1 triệu VND, không phải 1.000.000 triệu. Kiểm dấu phẩy/chấm của dữ liệu nhập và currency trong từng dòng.

Chọn value date thực tế khi mục tiêu là bảng tiền theo giá trị. Nếu dùng posting date, ghi rõ đó là góc nhìn kế toán và áp tương ứng cho phép so; đừng đổi cơ sở ngày âm thầm.

### Bước 5 — Dựng hai bảng opening–thu–chi–closing độc lập

Tổng hợp baseline theo ngày, actual theo ngày. Kiểm:

~~~
Từng ngày:
Opening + Thu − Chi − Closing = 0

Giữa các ngày:
Opening ngày sau − Closing ngày trước = 0

Toàn kỳ:
Opening đầu + Tổng thu − Tổng chi − Closing cuối = 0
~~~

Nếu có điều chỉnh opening, FX hoặc cấu trúc khác làm số dư thay đổi ngoài cash flows, phải bổ sung dòng/cầu nối có định nghĩa. Không để công thức sai rồi giải thích bằng một ghi chú chung “do hệ thống”.

### Bước 6 — Tính chênh theo ngày trước khi đọc nguyên nhân

Tính chênh thu, chênh chi, chênh net và chênh closing. Kiểm chênh closing nối với tổng chênh net và chênh opening.

Ngày có chênh lớn là điểm drill-down, không tự là ngày nguyên nhân gốc bắt đầu. Một khoản thu thiếu ngày 07 có thể tiếp tục làm chênh closing ngày 08/09 dù không có thêm sai lệch mới.

### Bước 7 — Nối theo từng nghĩa vụ và phân rã nguyên nhân

Dùng invoice/PO/payment/treasury/bank references để nối. Với partial, gộp hoặc nhiều đợt, lập nhóm chi tiết và tổng đối chiếu.

Bảng giải thích nên có forecast date/amount, actual date/amount, reference, loại nguyên nhân, đóng góp theo ngày và đóng góp toàn kỳ. Tránh một dòng “chênh khác” không có owner hoặc căn cứ.

SAP Learning mô tả cách đi từ nhóm cash flow đến đơn vị và transaction detail trong [Using Cash Flow Analytics for Forecast Variance Drill-Through](https://learning.sap.com/courses/applying-business-processes-in-treasury-and-working-capital-management/using-cash-flow-analytics-for-forecast-variance-drill-through_648e2caa-cffe-4c4e-abc7-7db1db5af1dd). Nếu dùng SAP Analytics Cloud, cần mô hình và tích hợp tương ứng; không giả định mọi bảng SAP tự có cùng dashboard.

### Bước 8 — Tách lỗi đo lường khỏi sai lệch nghiệp vụ

Nếu baseline và actual khác currency type, bank scope, calendar shift hoặc reconciliation filters, sửa cơ sở so trước. Sau đó mới giải thích bằng timing/amount thực tế.

Một chênh do duplicate import không phải doanh nghiệp chi nhiều hơn kế hoạch. Một khoản chưa cập nhật liquidity item có thể làm sai cơ cấu nhóm nhưng không làm tổng tiền thay đổi.

Giữ danh sách “điều chỉnh dữ liệu để so cùng cơ sở” tách với “sai lệch dự báo kinh tế”. Không cộng một adjustment kỹ thuật và cùng khoản chênh nghiệp vụ hai lần.

### Bước 9 — Cập nhật phần tương lai, giữ nguyên bản so quá khứ

Từ actual balance mới nhất, lập forecast còn lại. Loại phần đã actual xác nhận khỏi phép tính hiện hành và giữ đúng một phần residual nếu còn nghĩa vụ.

Không sửa ngày trong chứng từ kế toán chỉ để đồ thị dự báo đẹp hơn. Nếu ngày nguồn thật sai, xử lý bằng chức năng và căn cứ nghiệp vụ; nếu chỉ báo cáo chọn ngày sai, sửa report.

### Bước 10 — Bàn giao bằng kết luận định lượng

Một kết luận ngắn phải có số dư cuối dự kiến/actual, chênh, nguyên nhân có số tiền, ngày yếu nhất và phần cần cập nhật.

Ví dụ của ca chính:

“Actual cuối 11/12 là 278 triệu so baseline 540 triệu, thấp hơn 262 triệu. Phần giải thích gồm khoản vay 200 dời sang 14/12, thay đổi amount ròng −30 và phát sinh mới −32. Ngày 10/12 closing thấp nhất 150 triệu, thấp hơn mức giữ nội bộ 200 là 50. Giữ baseline 06/12 để đánh giá và cập nhật lịch LOAN ở forecast sau.”

Không biến kết luận này thành xác nhận ngân hàng cho phép chi đủ một amount tại một giờ chưa được kiểm. Khi câu hỏi chuyển sang khả dụng thực tế, cần nguồn available balance và điều kiện liên quan.

## 12. Các trường hợp cần cầu nối riêng

### 12.1. Opening khác nhau

Giả sử độc lập với ca chính, baseline dùng opening 500 nhưng sau đối chiếu xác định actual opening đúng là 490. Nếu chênh flows trong kỳ vẫn −262:

~~~
Chênh opening = 490 − 500 = −10
Chênh closing = −10 + (−262) = −272
~~~

Không gán −10 vào “khách hàng trả chậm trong kỳ” nếu đó là khác biệt nền từ trước. Cần giải thích vì sao baseline opening khác: thiếu dữ liệu lúc chốt, khác balance type hay lỗi số dư.

Phần này là ví dụ độc lập, không thay opening 500 của ca chính. Khi viết báo cáo thật, chỉ dùng bộ dữ kiện đã xác nhận cho lần phân tích.

### 12.2. Ngoại tệ và tỷ giá hiển thị

Ví dụ độc lập: baseline thu 1.000 USD với tỷ giá phân tích 25.000 VND/USD, tương đương 25 triệu VND. Actual thu 1.100 USD với tỷ giá phân tích 26.000 VND/USD, tương đương 28,6 triệu VND. Cùng ngày và cùng nghiệp vụ; không có phí.

Tổng chênh là +3,6 triệu VND. Chọn quy ước phân rã: amount theo tỷ giá baseline, sau đó tỷ giá theo amount actual:

~~~
Hiệu ứng lượng tiền:
(1.100 − 1.000) × 25.000 = 2,5 triệu VND

Hiệu ứng tỷ giá:
1.100 × (26.000 − 25.000) = 1,1 triệu VND

Tổng: 2,5 + 1,1 = 3,6 triệu VND
~~~

Có thể dùng quy ước phân rã khác nếu nhất quán, nhưng không trộn các công thức rồi tạo một phần “khác” không giải thích.

Nếu bank account bằng USD, tiền USD thực nhận tăng 100; phần 1,1 triệu là hiệu ứng quy đổi VND trong ví dụ phân tích, không phải ngân hàng nhận thêm một giao dịch VND riêng. Không tạo journal entry tiền gửi mới từ chênh display currency của bảng làm việc.

### 12.3. Phí, thuế và giá trị gộp/net

Một dự báo tiền chi phải được so trên cùng cơ sở với actual. Nếu forecast dùng invoice gross còn actual chỉ dùng bank transfer sau khấu trừ, cần cầu nối khoản khấu trừ hoặc giao dịch khác liên quan.

Không kết luận chi thấp hơn là tiết kiệm khi chỉ có phần đã trả người thụ hưởng còn phần thuế/phí phải nộp chưa xét. Cũng không cộng phí đã nằm trong actual gộp thành một actual phí lần thứ hai.

Với lệnh bị return, giữ dòng tiền ra và dòng hoàn lại theo ngày thực, cùng phần phí và nghĩa vụ hiện hành. Net cuối kỳ có thể nhỏ nhưng gross movement và nhu cầu tiền theo ngày vẫn khác baseline.

### 12.4. Chuyển nội bộ

Nếu cùng phạm vi chứa cả hai tài khoản A và B, một chuyển tiền A −100, B +100 có thể net 0 khi hai phía đã có hiệu lực. Ở từng tài khoản, cả hai phía vẫn cần để giải thích số dư.

Nếu chỉ phân tích A, không triệt tiêu với phía B nằm ngoài phạm vi. Nếu tiền ra A trước khi về B, bảng theo ngày phải thể hiện khoảng chuyển tiếp; không ép hai phía vào cùng ngày chỉ để nhóm net 0.

### 12.5. Forecast amount và ngày cùng thay đổi

Giả sử một khoản dự kiến chi 100 ngày 14, thực chi 110 ngày 15. Để giải thích không chồng lấn, có thể:

- Chuyển phần gốc 100 từ ngày 14 sang ngày 15: đóng góp +100 ngày 14, −100 ngày 15.
- Ghi phần amount tăng thêm: −10 ngày 15.

Ròng kỳ là −10 nếu cả hai ngày nằm trong kỳ. Nếu ngày 15 nằm ngoài kỳ, tác động trong kỳ khác; phải giữ đúng horizon.

Không ghi timing −110 rồi ghi thêm amount −10 mà thiếu điều chỉnh gốc. Điều đó đếm thừa phần chênh amount.

## 13. Bảng chẩn đoán khi bảng tiền chưa nối được

| Dấu hiệu | Kiểm trước | Hướng xử lý |
|---|---|---|
| Closing không bằng opening + net | Công thức, dấu, unit và dòng subtotal | Sửa phép tính/nguồn trước khi giải thích nghiệp vụ |
| Opening ngày sau khác closing trước | Mốc balance, ngày bị bỏ hoặc adjustment | Bổ sung cầu nối hợp lệ |
| Actual thiếu khoản đã thấy trên bank portal | Actual cutoff, import/posting và bank account | Kiểm nguồn, chưa gán là không phát sinh |
| Baseline quá khứ luôn khớp actual | Có bị sửa theo dữ liệu mới hoặc lấy current forecast không | Kiểm snapshot/version |
| Một khoản đúng total nhưng lệch nhiều ngày | Partial/gộp và timing | Matching theo nghĩa vụ, giữ hai ngày |
| Chi thấp hơn dự kiến nhưng AP còn nợ | Chậm chi, không phải giảm amount cuối | Giữ nghĩa vụ tương lai, giải thích timing |
| Dòng không có forecast | Phát sinh sau chốt hay thiếu scope/nguồn | Phân loại unplanned hoặc lỗi dữ liệu có căn cứ |
| Forecast cao hơn actual thu | Partial, dời kỳ, fee hoặc giá trị cuối khác | Chưa tự gọi là mất tiền/xóa nợ |
| Tổng cash khác nhưng gross thu/chi gần đúng | Sai opening, duplicate hoặc currency | Kiểm cầu nối nền và sources |
| Net khớp nhưng từng nhóm sai | Sai liquidity item hoặc hai chênh triệt tiêu | Kiểm cơ cấu, reference và gross |
| Forecast hiện hành thấp gấp đôi sau actual | Actual đã trong nền hoặc forecast chưa thay thế | Kiểm dữ liệu được tính một lần |
| Khác giữa hai app | Profile, source, certainty và date basis | Đồng bộ phạm vi trước khi so |
| Thay đổi tỷ giá làm chênh lớn | Display currency/rate type/date | Tách amount và FX |
| Ngày thấp tiền khác giữa hai bản | Calendar shift, timing hoặc profile | Giữ cùng cách biểu diễn ngày |
| Số dư cuối kỳ đủ nhưng vẫn có ngày thiếu | Timing của thu/chi | Theo dõi từng ngày và mức thấp nhất |

Một bản báo cáo chưa hoàn tất có thể vẫn hữu ích nếu ghi rõ phần đã giải thích và phần chưa xác minh. Không tạo một khoản “điều chỉnh ngân quỹ” bằng đúng số lệch để bảng tự cân.

## 14. Bài thực hành độc lập

### 14.1. Phạm vi và dữ liệu

Company code T200 có một tài khoản Z bằng VND. Đơn vị triệu VND. Kỳ 14–16/09/2026; số dư đầu ngày 14/09 là 400 cho cả baseline và actual.

Baseline chốt ngày 13/09 lúc 18:00. Actual đã được kiểm đủ đến hết 16/09. Chọn ngày giá trị; không có FX, thuế hoặc dòng tiền khác ngoài dữ kiện. Các ngày trong đề là ngày được dùng trực tiếp, không có calendar shift.

Dự kiến:

| Reference | Nội dung | Ngày | Thu | Chi |
|---|---|---|---:|---:|
| A | Thu khách hàng A | 14/09 | 180 | 0 |
| X | Trả supplier X | 14/09 | 0 | 120 |
| B | Thu khách hàng B | 15/09 | 100 | 0 |
| RENT | Tiền thuê | 15/09 | 0 | 80 |
| LOAN | Nhận khoản vay | 16/09 | 150 | 0 |
| EQP | Chi thiết bị | 16/09 | 0 | 200 |
| FEE-P | Phí đã dự kiến | 16/09 | 0 | 5 |

Actual:

| Reference | Ngày giá trị | Thu | Chi | Thông tin xác nhận |
|---|---|---:|---:|---|
| A, đợt 1 | 14/09 | 100 | 0 | Cùng khoản A |
| X | 14/09 | 0 | 120 | Đúng kế hoạch |
| FEE-U | 14/09 | 0 | 2 | Phí ngoài dự kiến |
| A, đợt 2 | 15/09 | 80 | 0 | Hoàn tất A |
| B | 15/09 | 90 | 0 | Số cuối hợp lệ, không còn nợ 10 |
| RENT | 15/09 | 0 | 80 | Đúng kế hoạch |
| EQP | 16/09 | 0 | 210 | Chi cuối hợp lệ cao hơn 10 |
| FEE-P | 16/09 | 0 | 5 | Đúng kế hoạch |
| LOAN | Chưa có trong kỳ | 0 | 0 | Xác nhận dời kỳ vọng sang 17/09 |

Mức giữ cuối ngày nội bộ trong ca học là 300. Đây chỉ là điều kiện bài tập, không phải hạn mức ngân hàng.

### 14.2. Yêu cầu tự làm

1. Lập bảng opening–thu–chi–net–closing của baseline và actual theo từng ngày.
2. Kiểm tổng thu, chi, net và số dư cuối kỳ của hai bảng.
3. Tính chênh thu, chi, net và closing theo quy ước A−F.
4. Giải thích từng khoản chênh, tách timing trong kỳ, timing ngoài kỳ, amount và phát sinh ngoài dự kiến.
5. Lập cầu nối từ closing baseline đến closing actual; không cộng chênh lũy kế hai lần.
6. Xác định ngày closing actual thấp nhất và mức thiếu so với ngưỡng 300.
7. Cho biết phần forecast nào cần chuyển sang bản điều hành sau 16/09, phần nào không nên tự tạo residual.
8. Nếu dùng actual closing 16/09 làm nền mới, có được cộng lại actual của cả kỳ không?
9. Viết một đoạn báo cáo kết luận có số liệu, nguyên nhân và giới hạn.

Hãy tự tính trước phần đáp án. Không sửa baseline để đưa A sang ngày 15 hoặc LOAN sang ngày 17 khi đang đánh giá bản dự kiến đã chốt 13/09.

## 15. Đáp án và giải thích

### 15.1. Bảng baseline

| Ngày | Opening F | Thu F | Chi F | Net F | Closing F |
|---|---:|---:|---:|---:|---:|
| 14/09 | 400 | 180 | 120 | +60 | 460 |
| 15/09 | 460 | 100 | 80 | +20 | 480 |
| 16/09 | 480 | 150 | 205 | −55 | 425 |
| Tổng | Không cộng | 430 | 405 | +25 | Cuối kỳ: 425 |

~~~
400 + 430 − 405 = 425
~~~

Chi ngày 16/09 gồm EQP 200 và FEE-P 5.

### 15.2. Bảng actual

| Ngày | Opening A | Thu A | Chi A | Net A | Closing A |
|---|---:|---:|---:|---:|---:|
| 14/09 | 400 | 100 | 122 | −22 | 378 |
| 15/09 | 378 | 170 | 80 | +90 | 468 |
| 16/09 | 468 | 0 | 215 | −215 | 253 |
| Tổng | Không cộng | 270 | 417 | −147 | Cuối kỳ: 253 |

~~~
400 + 270 − 417 = 253
~~~

Thu 15/09 là A đợt 2 80 + B 90 = 170. Chi 16/09 là EQP 210 + phí dự kiến 5 = 215. Không có LOAN actual trong kỳ.

### 15.3. Bảng chênh lệch

| Ngày | Chênh thu | Chênh chi | Chênh net | Chênh closing |
|---|---:|---:|---:|---:|
| 14/09 | −80 | +2 | −82 | −82 |
| 15/09 | +70 | 0 | +70 | −12 |
| 16/09 | −150 | +10 | −160 | −172 |
| Tổng kỳ | −160 | +12 | −172 | Cuối kỳ: −172 |

Kiểm lũy kế:

~~~
−82 + 70 = −12
−12 − 160 = −172
253 − 425 = −172
~~~

Chênh closing ngày 15/09 là −12 dù net ngày đó cao hơn forecast 70. Ngày trước đã thấp hơn 82; không dùng net ngày 15 để kết luận toàn vị thế đã vượt kế hoạch.

### 15.4. Giải thích theo khoản

| Reference | Giải thích | Đóng góp ròng toàn kỳ |
|---|---|---:|
| A | 80 thu chậm từ 14 sang 15 | 0 trong kỳ |
| X | Đúng ngày, đúng amount | 0 |
| B | Thu cuối 90 thay vì 100 | −10 |
| RENT | Đúng kế hoạch | 0 |
| LOAN | 150 dời từ 16 sang 17, ngoài kỳ | −150 |
| EQP | Chi 210 thay vì 200 | −10 |
| FEE-P | Đúng dự kiến | 0 |
| FEE-U | Chi phí mới 2 | −2 |
| Tổng | | −172 |

Theo ngày:

| Ngày | Timing | Amount | Ngoài dự kiến | Tổng |
|---|---:|---:|---:|---:|
| 14/09 | −80 của A | 0 | −2 phí mới | −82 |
| 15/09 | +80 của A | −10 của B | 0 | +70 |
| 16/09 | −150 của LOAN | −10 của EQP | 0 | −160 |
| Tổng | −150 | −20 | −2 | −172 |

A thu đủ 180; đây là sai lệch thời điểm, không phải mất 80. B không còn khoản phải thu 10 theo dữ kiện, nên không tự giữ một dự báo thu bổ sung 10 để bù baseline.

### 15.5. Cầu nối số dư cuối

~~~
Closing baseline                           425
LOAN dời ra ngoài kỳ                       −150
Amount: B −10 và EQP −10                    −20
Phí ngoài dự kiến                           −2
Closing actual                             253
~~~

Không cộng lại −82, +70 và −160 sau cầu nối này; đó là phân tích theo ngày của cùng chênh −172.

### 15.6. Ngày yếu nhất và mức thiếu

Closing actual thấp nhất trong ba ngày là 253 vào 16/09.

~~~
Mức thiếu so với ngưỡng nội bộ = 300 − 253 = 47
~~~

Đề không cho giờ thu/chi, nên chỉ kết luận mức cuối ngày. Không khẳng định đỉnh thiếu intraday cũng là 47.

Baseline có closing nhỏ nhất 425, nhưng actual xuống 253. Nhận khoản vay chậm 150 và chi thiết bị cao hơn góp phần làm điểm thấp khác với dự kiến.

### 15.7. Cập nhật forecast sau 16/09

Giữ baseline để đo sai lệch. Với bản điều hành mới, nền tại hết 16/09 là 253. LOAN 150 tiếp tục là khoản dự kiến 17/09 theo thông tin cập nhật, không phải actual đã có.

Nếu không có flow khác trong giả định:

~~~
253 + 150 = 403 dự tính sau nhận LOAN
~~~

Không tạo forecast B +10 vì đề đã xác nhận giá trị cuối 90 và không còn nghĩa vụ thu thêm. Không tạo residual của A vì đã nhận đủ 180.

Không cộng lại actual net −147 vào nền 253; nó đã nằm trong số dư đó. Nếu cộng thêm sẽ ra 106 trước forecast mới và tạo thiếu giả 147.

### 15.8. Kết luận mẫu

“Actual cuối 16/09 của T200 là 253 triệu VND so baseline 425 triệu, thấp hơn 172 triệu. Khoản vay 150 dời sang 17/09 giải thích phần timing ngoài kỳ; thay đổi số tiền B/EQP làm giảm thêm 20 và phí mới làm giảm 2. Thu A chậm 80 một ngày nhưng không làm giảm tổng thu kỳ. Ngày 16/09 closing thấp nhất 253, thiếu 47 so mức giữ nội bộ 300. Forecast điều hành sau kỳ dùng nền 253 và cập nhật LOAN; baseline 13/09 được giữ để đánh giá.”

Giới hạn cần ghi kèm là dữ liệu đã kiểm đủ trong phạm vi đề, dùng value date và chỉ phân tích cuối ngày. Thực hành trên hệ thống thật phải có reference, log và nguồn actual tương ứng.

## 16. Mẫu bảng giải thích có thể dùng khi bàn giao

| Trường | Nội dung cần điền |
|---|---|
| Phạm vi | Company code, bank accounts, currency, kỳ và date basis |
| Baseline | Timestamp/version, profile, opening và nguồn forecast |
| Actual | Cutoff, nguồn, mức độ đầy đủ và opening |
| Bảng theo ngày | Thu/chi/net/closing của hai bộ, chênh từng ngày |
| Matching | Reference gốc và các quan hệ partial/gộp |
| Nguyên nhân | Timing trong/ngoài kỳ, amount, unplanned, FX hoặc dữ liệu |
| Cầu nối | Opening variance + tổng flow variance = closing variance |
| Tác động | Ngày yếu nhất, amount theo ngưỡng và giới hạn intraday |
| Cập nhật | Forecast còn lại, version mới và người phụ trách |
| Ngoại lệ | Khoản chưa xác minh và bước tiếp theo |

Trước khi xác nhận, kiểm bốn phép nối: từng ngày tự cân; opening ngày sau nối closing ngày trước; tổng flow variance nối closing variance; tổng nguyên nhân nối đúng phần chênh đang giải thích.

Một bảng tiền hữu ích không chỉ dự báo số cuối. Nó cho thấy thời điểm tiền thay đổi, chứng minh vì sao thực tế khác dự kiến và cung cấp dữ liệu có thể truy lại để cập nhật forecast tiếp theo.
