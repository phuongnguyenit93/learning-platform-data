# Đối chiếu số đo sau khi công cụ ngoài tự tổng hợp

> **Trọng tâm bài học:** Đối chiếu lại số đo ở từng tầng và từng mức tổng hợp sau khi dữ liệu SAP đi vào Excel hoặc công cụ BI, không chỉ so một ô grand total. **Nguyên tắc cốt lõi:** Giữ đúng tập khóa, đơn vị, phạm vi và quy tắc của từng chỉ tiêu; chỉ sửa tầng có bằng chứng sai rồi kiểm lại cả chi tiết, nhóm và tổng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại số đo cộng được, cộng được theo một số chiều và không cộng được để chọn phép kiểm phù hợp.
2. Lập bridge R0–R3 và tìm điểm khác biệt đầu tiên từ đầu ra nguồn đến báo cáo.
3. Tính lại biên, tỷ lệ, distinct và tồn ngày chốt từ fixture, phân biệt total hợp lệ với tổng các ô hiển thị.
4. Chẩn đoán lỗi kiểu số, subtotal lẫn chi tiết, fan-out, mất dòng 0, thiếu tiền và sai lệch bù trừ.
5. Kiểm measure trên mô hình Import học tập và nêu giới hạn khi chuyển sang BW DirectQuery.
6. Lập hồ sơ nghiệm thu sau sửa có kỳ vọng, ngoại lệ và giới hạn bằng chứng, không dùng quyền rộng hơn để làm số khớp.

Một truy vấn SAP trả đúng ba dòng theo sản phẩm không bảo đảm một báo cáo Excel hoặc Power BI sẽ có tổng đúng. Công cụ ngoài có thể cộng lại tỷ lệ, cộng số khách hàng phân biệt giữa các nhóm chồng lấn, hoặc cộng tồn kho của nhiều ngày. Ngược lại, một dòng tổng không bằng tổng các dòng đang thấy cũng chưa chắc là lỗi: đó có thể là kết quả đúng khi tính lại một chỉ tiêu không cộng được.

Bài này đi từ một số đo trên báo cáo về tập dữ liệu đã nạp và bằng chứng nguồn, tìm đúng tầng bắt đầu sai rồi kiểm tra lại sau sửa. Phạm vi thuộc **SAP Data Analytics**: giữ ý nghĩa của số liệu từ chứng từ SAP, qua lớp mô hình hoặc giao diện được hỗ trợ, tới công cụ tiêu thụ. Không bàn chọn lại công cụ BI hay thiết lập kết nối từ đầu.

**Phạm vi thực hành:** mọi mã công ty, chứng từ, sản phẩm, số tiền và kết quả quan sát trong bài đều là dữ liệu tổng hợp. Không có kết nối SAP thật, không có tài khoản hay thông tin đăng nhập. DAX và JavaScript bên dưới là ví dụ cho mô hình học tập; kết quả ghi trong bài là kỳ vọng tính từ fixture, không phải biên bản đã chạy Power BI, Excel hoặc SAP.

## 1. Chốt câu hỏi trước khi sửa cách tổng hợp

Mục tiêu không phải làm cho hai ô tổng trông giống nhau. Cần trả lời được bốn câu hỏi:

1. Cả hai phía có đang đọc đúng cùng tập dữ liệu được phép hay không?
2. Một dòng trong tập đã nạp là dòng chứng từ, dòng theo sản phẩm hay một subtotal có sẵn?
3. Công cụ ngoài đã áp dụng phép tính nào ở dòng chi tiết, subtotal và grand total?
4. Kết quả đúng ở mức nào, còn giới hạn nào chưa có bằng chứng?

Ví dụ, một bảng có ba sản phẩm và cột `CUSTOMER_COUNT` bằng 3, 3, 2 không cho phép kết luận có tám khách hàng. Một khách có thể mua nhiều sản phẩm. Nếu chỉ có ba số đếm mà không có tập khóa hoặc kết quả tổng do nguồn tính, số khách hàng toàn phạm vi chưa thể xác định.

Cũng không phải mọi phép cộng sau khi nạp đều sai. Doanh thu theo các nhóm sản phẩm loại trừ nhau có thể cộng thành doanh thu chung nếu tất cả cùng đơn vị, cùng snapshot, đầy đủ và không chứa dòng tổng trộn vào. Việc đầu tiên là phân loại khả năng tổng hợp của từng số đo, không tắt tổng hợp đồng loạt.

### 1.1. Ba loại phép đo cần phân biệt

| Loại số đo | Câu hỏi nghiệp vụ | Có thể cộng ở đâu? | Bằng chứng còn phải giữ |
|---|---|---|---|
| Cộng được trong phạm vi xác định | Doanh thu USD của các dòng hợp lệ | Các tập dòng không chồng lấn, cùng tiền tệ và cùng chính sách ghi nhận | Khóa dòng, dấu, phạm vi, số thiếu, độ phủ |
| Cộng được theo một số chiều nhưng không theo thời gian | Tồn cuối ngày của từng sản phẩm | Cùng ngày chốt, cùng đơn vị; không cộng các ngày thành tồn cuối kỳ | Ngày chốt, khóa snapshot, độ đầy đủ từng đối tượng |
| Không cộng được trực tiếp | Tỷ lệ biên, số khách phân biệt, bình quân | Phải tính lại từ thành phần hoặc tập khóa theo đúng ngữ cảnh | Tử/mẫu, trọng số, khóa distinct, quy tắc mẫu 0 |

SAP mô tả trường hợp tồn kho cộng theo sản phẩm/kho nhưng cần cách tổng hợp riêng theo thời gian trong [Exception Aggregation Last Value and Average](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a5dd3037df51cece10000000a42189b.html). Bảng trên là hợp đồng thực hành, không khẳng định rằng mọi loại tồn hoặc mọi giao diện bên ngoài tự giữ đầy đủ quy tắc BW đó.

### 1.2. Bốn tầng bằng chứng

| Tầng | Cần chốt gì? | Ví dụ vật chứng |
|---|---|---|
| R0: số tham chiếu độc lập | Cùng ngữ nghĩa, bộ lọc và phạm vi đã được phép | Kết quả nguồn theo sản phẩm và toàn phạm vi; bảng khóa của fixture |
| R1: dữ liệu qua giao diện | Đối tượng, cấp chi tiết, cột trả về, các dòng tổng | Lược đồ và kết quả trả về của lần trích học tập |
| R2: mô hình ngoài sau biến đổi | Kiểu số, quan hệ, phép nhóm, số dòng và giá trị sau nạp | Bảng đã nạp, metadata và công thức measure |
| R3: báo cáo | Các chiều hiển thị, filter, aggregation, định dạng và total | Ma trận kiểm từng ô theo sản phẩm/tổng và phần số nền |

Nếu R1 đã lệch R0, đổi `Sum` thành `Average` ở R3 không sửa được dữ liệu bị nhân ở R1. Nếu R2 đúng và chỉ tỷ lệ ở R3 sai, chưa có căn cứ yêu cầu sửa chứng từ nguồn. Cần định vị điểm khác biệt đầu tiên có bằng chứng.

## 2. Nhận diện cách công cụ ngoài đang tính

### 2.1. Cột số, measure và ô hiển thị không phải một thứ

Một cột chứa `MARGIN_PCT` có thể chỉ là các giá trị tỷ lệ mà nguồn đã tính ở một cấp nhất định. Khi kéo cột đó vào một visual, phép tổng hợp tự động không biết hợp đồng nghiệp vụ của bạn. Một measure có công thức tính lại từ tổng tử và tổng mẫu giải một bài toán khác với `SUM` hay `AVERAGE` trên cột tỷ lệ.

[Microsoft: Work with aggregates in Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/service-aggregates) mô tả việc visual có thể tổng hợp dữ liệu và cách kiểu trường ảnh hưởng các lựa chọn. Khi kiểm một báo cáo cụ thể, ghi lại trường thực đang dùng, phép tổng hợp hiện tại và công thức nếu là measure; đừng suy từ nhãn do người dựng báo cáo đặt.

Một cột tên “Doanh thu” vẫn có thể đang được đếm. Một measure tên “Tổng số khách” vẫn có thể cộng các số distinct đã có sẵn. Tên đẹp không phải bằng chứng về phép tính.

### 2.2. PivotTable trên bảng thường khác PivotTable trên nguồn OLAP

Với dữ liệu worksheet hoặc bảng thường, kiểm cả kiểu trường và phần thiết lập tổng hợp. Excel có thể dùng `SUM` cho số và `COUNT` cho dữ liệu không phải số. Nếu khoản tiền bị nhận thành chuỗi, báo cáo có thể hiện số ô có dữ liệu thay cho số tiền. Đổi tên trường thành “Sum of Amount” không chuyển chuỗi thành số.

Tài liệu [Calculate values in a PivotTable](https://support.microsoft.com/en-us/excel/calculate-values-in-a-pivottable) cũng phân biệt tính toán theo loại nguồn. Không áp nguyên thao tác thay summary function của PivotTable thường cho một truy vấn OLAP. Với nguồn OLAP, phép tính có thể thuộc định nghĩa phía nguồn và khả năng chỉnh sửa khác.

Ở bài này, đường thực hành Excel là một bảng dữ liệu tổng hợp nạp vào mô hình học tập, không giả định mọi SAP Excel add-in hoạt động như PivotTable trên worksheet.

### 2.3. Import từ BW không phải bản sao nguyên vẹn của màn hình SAP

Với đường Import được mô tả trong [Import versus DirectQuery for SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery), các chiều được chọn quyết định tập phẳng được đưa vào cache. Nếu nạp tỷ lệ theo từng nhóm rồi cộng tiếp ở phía ngoài, đó là một phép tính mới trên dữ liệu đã có.

Tránh suy luận rằng một dòng trong tập phẳng luôn tương ứng một dòng chứng từ. Nguồn có thể đã trả một dòng cho mỗi tổ hợp công ty/sản phẩm/kỳ. Khi đó `COUNTROWS` đếm tổ hợp đã nạp, không đếm giao dịch. Phải ghi grain của kết quả trả về trước khi dùng số đếm.

### 2.4. Không mang DAX Import sang BW DirectQuery một cách máy móc

BW DirectQuery có những giới hạn khác nguồn quan hệ. [Tài liệu Microsoft về DirectQuery và SAP BW](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw) nêu các giới hạn mô hình, biểu thức và visual, trong đó có việc không đổi aggregation của cột trên visual theo cách thông thường.

Vì vậy, các measure cục bộ trong bài chỉ minh họa cho **bảng fixture đã Import vào một mô hình tabular học tập**. Không coi chúng là bộ công thức được bảo đảm chạy trên BW DirectQuery. Nếu đang dùng BW DirectQuery, cần đối chiếu measure nguồn và kết quả qua giao diện được hỗ trợ, rồi xác nhận cách triển khai với người quản lý mô hình.

## 3. Hợp đồng đối chiếu của tình huống

Nhóm báo cáo nhận phản hồi: “Doanh thu theo sản phẩm nhìn đúng, nhưng tổng tỷ lệ biên và số khách sai.” Đơn vị nghiệp vụ yêu cầu giữ đủ cả giao dịch âm và giao dịch bằng không, kiểm đúng từng khóa rồi mới nghiệm thu tổng.

### 3.1. Lát dữ liệu AGG-05/S1

| Thành phần | Giá trị đã chốt cho lượt chính |
|---|---|
| Nguồn/client/ledger | SYN / 100 / 0L |
| Công ty | A100 |
| Năm và kỳ tài chính | 2026 / 011; mã kỳ được cho sẵn, không suy từ tháng dương lịch |
| Trạng thái | POSTED |
| Snapshot | S1, bất biến trong lượt kiểm |
| Tiền tệ | USD; tất cả giá trị là USD đầy đủ, không phải nghìn USD |
| Doanh thu | `NET_AMOUNT`, đã bao gồm dấu của dòng đảo trong fixture |
| Giá vốn | `COST_AMOUNT`, cùng USD và quy ước dấu với doanh thu |
| Biên tiền | Tổng doanh thu trừ tổng giá vốn |
| Tỷ lệ biên | Biên tiền chia doanh thu trong đúng nhóm; mẫu 0 không công bố tỷ lệ số |
| Khách hàng | Distinct khóa khách hàng, không cộng số distinct của nhóm con |
| Chứng từ | Distinct khóa chứng từ, không đếm số dòng hoặc số sản phẩm |
| Quyền | Phạm vi A100 đã được phê duyệt cho vai trò thử nghiệm mô phỏng U_A |
| So sánh tiền | So giá trị nền chính xác của fixture; không nới dung sai để che lỗi |

Mã và trường là hợp đồng của dữ liệu học tập, **không phải cấu trúc hay khóa chuẩn của bảng SAP bất kỳ**. Ở triển khai thật phải xác nhận đúng đối tượng được phép trích và định nghĩa số đo của nguồn.

### 3.2. Khóa và mức chi tiết

- Khóa chứng từ của fixture gồm nguồn, client, công ty, năm tài chính, số chứng từ.
- Khóa dòng thêm mã dòng chứng từ; `L01` đến `L12` chỉ là mã quan sát để trình bày.
- Khóa khách dùng nguồn, client, công ty và mã khách theo quy định của fixture.
- Một dòng của bảng giao dịch chính là một dòng chứng từ, không phải một ngày hoặc một sản phẩm.
- Snapshot là thuộc tính ngữ cảnh đối chiếu. Không thêm snapshot vào khóa nghiệp vụ để che việc nạp hai ảnh chụp của cùng đối tượng.

Khi minh họa DAX, `DOC_KEY` và `CUSTOMER_KEY` được chuẩn bị từ hợp đồng khóa đầy đủ trước khi nạp. Không hướng dẫn ghép chuỗi tùy ý rồi mặc định không thể va chạm; trong dữ liệu thật, ưu tiên khóa ổn định mà nguồn và đội dữ liệu đã xác nhận.

## 4. Fixture và bộ số tham chiếu

### 4.1. Tám dòng thuộc phạm vi chính

Tất cả tám dòng bên dưới có nguồn SYN, client 100, ledger 0L, công ty A100, năm 2026, kỳ 011, trạng thái POSTED, snapshot S1, tiền tệ USD và đơn vị EA. Các thuộc tính chung vẫn phải tồn tại trong hợp đồng, dù không lặp lại ở từng cột của bảng rút gọn.

| LINE_ID | DOCUMENT | ITEM | PRODUCT | CUSTOMER | NET_AMOUNT | COST_AMOUNT | QTY |
|---|---|---|---|---|---:|---:|---:|
| L01 | D001 | 10 | P1 | C01 | 120 | 90 | 2 |
| L02 | D001 | 20 | P2 | C01 | 80 | 40 | 1 |
| L03 | D002 | 10 | P1 | C02 | 200 | 150 | 4 |
| L04 | D003 | 10 | P2 | C02 | 50 | 20 | 1 |
| L05 | D004 | 10 | P1 | C03 | -40 | -30 | -1 |
| L06 | D005 | 10 | P3 | C01 | 0 | 0 | 0 |
| L07 | D006 | 10 | P3 | C04 | 90 | 60 | 3 |
| L08 | D007 | 10 | P2 | C03 | 100 | 70 | 2 |

D001 có hai dòng thuộc hai sản phẩm. C01 xuất hiện ở ba sản phẩm. Hai đặc điểm này được đưa vào có chủ ý để kiểm việc cộng sai số distinct. L05 là dòng âm của tình huống học tập; không tự lấy trị tuyệt đối. L06 là dòng hợp lệ bằng không, không phải dòng thiếu số tiền.

### 4.2. Bốn dòng ranh giới chỉ để kiểm bộ lọc

Bốn dòng sau không thuộc lát chính. Nguồn/client/ledger/năm/trạng thái vẫn là SYN/100/0L/2026/POSTED. Mỗi dòng có khóa chứng từ riêng, item 10 và khách C99; PRODUCT = P9, QTY = 1 EA. Không cộng chúng vào kết quả chuẩn của tám dòng.

| LINE_ID | DOCUMENT | COMPANY | PERIOD | SNAPSHOT | CURRENCY | NET_AMOUNT | COST_AMOUNT | Lý do bị loại |
|---|---|---|---|---|---|---:|---:|---|
| L09 | D901 | B200 | 011 | S1 | USD | 300 | 200 | Khác công ty, ngoài phạm vi U_A |
| L10 | D902 | A100 | 012 | S1 | USD | 400 | 300 | Khác kỳ |
| L11 | D903 | A100 | 011 | S1 | EUR | 80 | 50 | Khác tiền tệ của phép kiểm USD |
| L12 | D904 | A100 | 011 | S0 | USD | 999 | 800 | Khác snapshot |

Đây là dữ liệu mô phỏng công khai trong bài, không phải đề nghị mở quyền thật để xem B200. Khi nghiệm thu hệ thống thật, xác nhận các ca ranh giới bằng dữ liệu và bằng chứng nằm trong thẩm quyền; không dùng tài khoản rộng quyền chỉ để làm tổng khớp.

### 4.3. Bộ số theo sản phẩm

| PRODUCT | Dòng | Chứng từ distinct | Khách distinct | NET, USD | COST, USD | MARGIN, USD | MARGIN_PCT | QTY, EA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 | 3 | 3 | 3 | 280 | 210 | 70 | 25.000000% | 5 |
| P2 | 3 | 3 | 3 | 230 | 130 | 100 | 43.478261% | 4 |
| P3 | 2 | 2 | 2 | 90 | 60 | 30 | 33.333333% | 3 |
| Toàn phạm vi, tính lại | 8 | 7 | 4 | 600 | 400 | 200 | 33.333333% | 12 |

Dòng cuối không phải phép cộng mọi cột ở ba dòng trên. Chỉ các đại lượng có phép cộng hợp lệ mới được cộng:

- Doanh thu: 280 + 230 + 90 = 600 USD.
- Giá vốn: 210 + 130 + 60 = 400 USD.
- Biên tiền: 70 + 100 + 30 = 200 USD.
- Khóa dòng đóng góp: 3 + 3 + 2 = 8 vì mỗi dòng thuộc đúng một sản phẩm ở fixture này.
- Chứng từ: hợp tập {D001,D002,D004}, {D001,D003,D007}, {D005,D006}, được bảy khóa, không phải tám.
- Khách: hợp tập {C01,C02,C03}, {C01,C02,C03}, {C01,C04}, được bốn khóa, không phải tám.
- Tỷ lệ: 200 / 600 = 1/3; không cộng ba tỷ lệ và không lấy trung bình đều ba sản phẩm.

Các phần trăm ở bảng đã làm tròn để đọc. Đối chiếu giữ phân số hoặc độ chính xác đủ ở giá trị nền, không cộng các số hiển thị đã làm tròn rồi lấy đó làm chuẩn.

### 4.4. Bộ số chi tiết theo chứng từ

| DOCUMENT | Dòng | NET, USD | COST, USD | MARGIN, USD |
|---|---:|---:|---:|---:|
| D001 | 2 | 200 | 130 | 70 |
| D002 | 1 | 200 | 150 | 50 |
| D003 | 1 | 50 | 20 | 30 |
| D004 | 1 | -40 | -30 | -10 |
| D005 | 1 | 0 | 0 | 0 |
| D006 | 1 | 90 | 60 | 30 |
| D007 | 1 | 100 | 70 | 30 |

Bảng này giúp thấy việc đếm tám dòng là tám chứng từ sai ở D001 và việc loại dòng 0 làm mất riêng D005. D004 góp biên âm -10 USD; tỷ lệ riêng của nó là 25% vì tử và mẫu cùng âm. Phần trăm dương không biến dòng đảo thành một giao dịch sinh biên tiền dương.

## 5. Định vị điểm tổng hợp sai bằng bridge đối chiếu

### 5.1. Luồng kiểm tra

```mermaid
flowchart TD
    A["Chốt phạm vi AGG-05 và snapshot S1"] --> B["Xác nhận khóa và bộ số nguồn"]
    B --> C["Đọc grain của dữ liệu qua giao diện"]
    C --> D["Đo số dòng và giá trị sau nạp"]
    D --> E["Kiểm trường, kiểu và công thức trên visual"]
    E --> F["So từng dòng rồi sản phẩm và chứng từ"]
    F --> G["Tính lại tỷ lệ và distinct ở tổng"]
    G --> H{"Cùng ngữ nghĩa và cùng tập khóa?"}
    H -->|"Có"| I["Lưu bằng chứng và giới hạn kết luận"]
    H -->|"Không"| J["Giữ ngoại lệ, sửa đúng tầng trong bản thử"]
    J --> D
```

### 5.2. Không so số dòng của hai grain khác nhau

Giả sử R1 có hai phương án học tập, được chạy độc lập:

| Phương án | Grain thực của R1 | Số dòng R1 | Điều có thể kiểm trực tiếp |
|---|---|---:|---|
| A: trích chi tiết | Một dòng chứng từ | 8 | Tập khóa dòng, từng giá trị, hợp tập khách/chứng từ |
| B: trích tổng hợp | Một sản phẩm trong lát AGG-05/S1 | 3 | Doanh thu/giá vốn theo sản phẩm; không tự suy ra tập khóa chi tiết |

Phương án B có ba dòng không đồng nghĩa mất năm dòng chứng từ. Đó có thể là kết quả đúng của phép nhóm. Nhưng B cũng không có đủ thông tin để chứng minh đã đối chiếu từng dòng nguồn. Kết luận phải theo đúng độ sâu bằng chứng.

Nếu nguồn có `SOURCE_LINE_COUNT` trên mỗi sản phẩm, có thể cộng 3 + 3 + 2 để kiểm tổng dòng đóng góp trong hợp đồng không chồng lấn. Giá trị đó khác `COUNTROWS` trên ba dòng đã nạp. Đừng đổi tên hai số cùng thành “Số dòng” rồi so 8 với 3.

### 5.3. Bridge ba cấp cho phương án A

| Cấp kiểm | Kết quả bắt buộc | Vì sao cần cấp này? |
|---|---|---|
| Chi tiết | Đúng L01–L08, mỗi khóa một lần; tiền từng khóa khớp | Chặn mất dòng 0, nhân dòng và sai lệch bù trừ |
| Sản phẩm/chứng từ | Khớp bảng mục 4.3 và 4.4 | Chặn mapping sai chiều dù tổng toàn phạm vi khớp |
| Toàn phạm vi | 600/400/200 USD; tỷ lệ 1/3; 7 chứng từ; 4 khách | Kiểm cách tổng hợp khi bỏ chiều khỏi visual |

Ghi `delta = giá trị phía ngoài − giá trị tham chiếu`. Với mỗi đại lượng tiền, theo dõi cả tổng delta có dấu và tổng trị tuyệt đối delta trên các cặp khóa hợp lệ. Hai delta +20 và -20 có net 0 nhưng trị tuyệt đối 40, nên chưa đạt chi tiết.

Chỉ tính delta dòng khi cả hai phía có đúng một dòng cho khóa và giá trị cần so đều có đủ. Nếu một phía trùng khóa, thiếu khóa hoặc `NULL`, phân loại ngoại lệ đó trước; không gom tổng theo khóa trùng rồi trình bày như một cặp dòng đã so hợp lệ.

### 5.4. Chỉ thêm một thay đổi giữa hai lượt quan sát

Một thay đổi có thể là bỏ chiều sản phẩm khỏi visual, đổi field từ cột sang measure, hoặc thay một quan hệ trong mô hình thử. Giữ các điều kiện khác để thấy thay đổi đó ảnh hưởng gì. Không đồng thời đổi kỳ, refresh sang snapshot mới và thay công thức rồi kết luận công thức là nguyên nhân.

Đối với dữ liệu đã Import, “nguồn hiện tại” và “cache đã nạp” có thể không cùng mốc. Nếu chưa có bản nguồn tại cùng S1, ghi chưa so được thay vì nới dung sai. Không tạo lịch refresh hoặc xuất dữ liệu thật trong bài này.

## 6. Chẩn đoán các ca tự tổng hợp sai

Mỗi ca dưới đây bắt đầu từ fixture gốc, trừ khi ghi rõ một biến thể. Không cộng dồn các lỗi để tính kết quả.

### 6.1. Amount bị đếm hoặc lấy bình quân

Nếu tám `NET_AMOUNT` bị nạp thành chuỗi và trường ở vùng giá trị bị `COUNT`, kết quả đếm các giá trị có dữ liệu có thể là 8. Trong fixture không có ô thiếu, đó là tám ô, không phải tám USD. Nếu dùng `AVERAGE` trên tám số doanh thu đã nhận đúng kiểu số, kết quả là 600 / 8 = 75 USD trên một dòng, không phải tổng doanh thu.

Phép sửa phải gồm xác nhận kiểu số, các lỗi chuyển đổi, tên trường và phép tổng hợp đúng ở bản thử. Nếu một giá trị dùng dấu thập phân khác locale, không được đổi lỗi chuyển kiểu thành 0 cho phép cộng chạy tiếp. Giữ lỗi để tìm đúng dòng và chặn nghiệm thu.

Kiểm sau sửa: P1 = 280, P2 = 230, P3 = 90, grand total = 600; có tám khóa và không có lỗi chuyển kiểu. Chỉ nhìn tổng 600 chưa kiểm được việc gán nhầm sản phẩm.

### 6.2. Cộng hoặc bình quân các tỷ lệ sản phẩm

Tổng ba tỷ lệ nền là khoảng 101.811594%. Trung bình đều ba tỷ lệ là khoảng 33.937198%. Cả hai đều khác 200 / 600 = 33.333333% của toàn phạm vi.

Trọng số đúng không phải “mỗi sản phẩm một phiếu”. Trong hợp đồng này, tổng biên và tổng doanh thu là thành phần để tính lại. Việc lấy tỷ lệ nhóm nhân trọng số chỉ tương đương khi dùng đúng mẫu số có dấu, cùng tập dữ liệu và đủ độ chính xác; cách dễ đọc, dễ kiểm là giữ hai thành phần tiền rồi chia ở ngữ cảnh hiện tại.

Cũng không lấy `AVERAGE` tỷ lệ từng dòng để chữa lỗi. Bỏ riêng dòng L06 có mẫu 0, bình quân đều bảy tỷ lệ dòng là khoảng 35.476190%, vẫn không phải tỷ lệ kỳ. Có dòng âm, nên “trọng số” không nên được giải thích máy móc như bình quân các trọng số dương.

**Ngoại lệ:** nếu doanh thu của một nhóm bằng 0, tỷ lệ chưa xác định theo hợp đồng. Giữ biên tiền và trạng thái mẫu 0; không thay bằng 0% rồi để người xem hiểu đó là biên bằng không. Một nhóm toàn dòng 0 cũng khác một nhóm không có dòng.

### 6.3. Cộng các số distinct đã tổng hợp

Theo sản phẩm, số khách là 3/3/2 và số chứng từ là 3/3/2. Cộng từng cột đều ra 8, nhưng số đúng của toàn lát lần lượt là 4 và 7. Hai chỉ tiêu có cùng ba số đầu vào nhưng đáp án tổng khác nhau, cho thấy cộng lại là sai về thông tin, không chỉ sai công thức cụ thể.

Tài liệu [DISTINCTCOUNT của Microsoft](https://learn.microsoft.com/en-us/dax/distinctcount-function-dax) giải thích vì sao distinct total không phải tổng các distinct nhóm con. Với fixture này, có thể tính lại nhờ giữ các khóa. Nếu chỉ nhập ba số đếm, cần xin một đầu ra tổng tương ứng hoặc tập khóa được phép; không thể khôi phục quan hệ chồng lấn bằng `SUM`, `MAX` hay `AVERAGE` của ba số.

Bổ sung một cột “GrandTotal = 4” lặp trên cả ba dòng rồi cộng thành 12 cũng không sửa được vấn đề. Một scalar tổng có sẵn phải có grain và quy tắc hiển thị riêng; không được đóng giả measure cộng được.

### 6.4. Nạp lẫn subtotal với dòng chi tiết

Biến thể độc lập: sau tám dòng, tập đã nạp có thêm một dòng `ROW_KIND = TOTAL` mang NET = 600, COST = 400. Nếu visual cộng cả chín dòng, doanh thu thành 1200, giá vốn thành 800 và biên thành 400. Tỷ lệ vẫn là 1/3, nên tỷ lệ đúng không phát hiện được lỗi nhân đôi này.

Phải biết nguồn đang trả chi tiết, dòng tổng hay cả hai. Nếu có loại dòng được xác định rõ trong hợp đồng, lọc đúng loại ngay ở tầng nhận dữ liệu hoặc mô hình thử và giữ một tập đối chiếu subtotal riêng. Không dùng quy tắc “dòng nào tên rỗng thì xóa” vì tên rỗng có thể là ngoại lệ master thật.

Không làm phẳng các cấp hierarchy rồi cộng tất cả cha/con. Một nút cha đã bao gồm con không phải một giao dịch bổ sung. Đối chiếu dùng cấp lá không chồng lấn hoặc truy vấn từng cấp theo đúng semantics nguồn.

### 6.5. Quan hệ làm nhân dòng trước khi tổng hợp

Biến thể độc lập: bảng sản phẩm làm giàu có hai tên cho P1 và một tên cho mỗi P2/P3; join không chốt ngôn ngữ làm mỗi dòng P1 xuất hiện hai lần. Kết quả thành 11 dòng, NET = 880, COST = 610, MARGIN = 270; tỷ lệ khoảng 30.681818%.

Nguyên nhân nằm trước `SUM`. Đổi visual thành `AVERAGE` không giữ đúng doanh thu. `SUM(DISTINCT NET_AMOUNT)` cũng không có ý nghĩa khử trùng theo khóa; trong dữ liệu thật, hai giao dịch khác nhau hoàn toàn có thể cùng số tiền.

Ở bản thử, xác nhận quan hệ một tên cho đúng khóa sản phẩm/ngôn ngữ/phạm vi đã chốt hoặc chọn mô hình chiều đúng nghiệp vụ. Sau sửa, kiểm mỗi L01–L08 đúng một lần và quay về 600/400/200, không chỉ kiểm cột tên không còn lặp.

### 6.6. Grand total khớp nhưng chi tiết vẫn sai

Biến thể độc lập: phía ngoài đổi NET của L01 từ 120 thành 140, NET của L03 từ 200 thành 180; mọi trường khác giữ nguyên. Cả hai dòng đều P1, nên doanh thu P1 vẫn 280 và tổng chung vẫn 600. Giá vốn, biên tiền theo sản phẩm, tỷ lệ sản phẩm và các số distinct đều vẫn có thể khớp.

Đối chiếu theo khóa trả L01 delta +20, L03 delta -20; tổng delta = 0, tổng trị tuyệt đối = 40. Mức chứng từ cũng phát hiện D001 tăng 20 và D002 giảm 20. Vì vậy, bộ kiểm chỉ gồm sản phẩm và grand total chưa đủ bảo đảm chi tiết.

Không chia đều chênh lệch hoặc sửa số nguồn để làm báo cáo đẹp. Giữ hai khóa, giá trị trước/sau và công thức hoặc bước biến đổi liên quan trong hồ sơ; tìm điểm đầu tiên chúng khác ở R1/R2/R3.

### 6.7. Dòng 0 biến mất

Biến thể độc lập: L06 bị loại vì một bước coi 0 là “không có dữ liệu”. NET/COST/MARGIN vẫn 600/400/200 và số khách vẫn 4. Nhưng chỉ còn bảy dòng và sáu chứng từ; P3 còn một dòng thay vì hai.

Nếu hợp đồng báo cáo chỉ hiển thị các sản phẩm có doanh thu khác 0, P3 vẫn xuất hiện vì còn L07. Người xem càng khó thấy thiếu D005. Cần kiểm tập khóa ở tầng cho phép, không chỉ nhìn biểu đồ. Với nguồn đã tổng hợp không giữ khóa, phải bổ sung bằng chứng độ phủ phù hợp hoặc ghi rõ chưa bảo đảm mức chi tiết.

### 6.8. Giá trị thiếu bị `SUM` bỏ qua

Biến thể độc lập: COST của L04 là `NULL`, không còn là 20. Tổng phần giá vốn đã biết là 380. Lấy 600 - 380 thành biên 220 rồi công bố như dữ liệu đầy đủ là sai hợp đồng, dù phép cộng số đã biết không sai.

Cần mang theo số dòng thiếu và trạng thái công bố. Với fixture biến thể, có tám dòng, một dòng thiếu thành phần tiền, nên không công bố bộ NET/COST/MARGIN đã duyệt; vẫn có thể giữ tổng phần biết riêng để điều tra và ghi rõ ý nghĩa.

Không tự đổi NULL thành 0, xóa L04 hoặc nới dung sai. Nguồn có chính sách khác phải xác nhận riêng; bài này chọn cổng nghiêm ngặt: thiếu bất kỳ thành phần tiền của nhóm thì nhóm đó chưa đủ điều kiện công bố bộ số.

## 7. Minh họa measure tường minh trên fixture Import

### 7.1. Điều kiện dùng công thức

Đoạn DAX sau dành cho **mô hình tabular học tập Import** có bảng `Sales` chứa đúng tám dòng chính, với các cột cùng tên như fixture và `DOC_KEY`, `CUSTOMER_KEY` đầy đủ. Các cột tiền đã nhận kiểu số phù hợp; không có phép join nhân dòng. Không nạp bốn dòng ranh giới vào bảng này, hoặc phải có bộ lọc ngữ cảnh tương đương được giữ và kiểm riêng.

Tạo từng measure riêng, không dán cả khối như một câu lệnh đơn. Đây là định nghĩa minh họa, chưa chạy trong DAX runtime của bài. Không áp khối này cho BW DirectQuery, không sử dụng nó để thay kiểm soát quyền và không dùng `ALL` để bỏ phạm vi dữ liệu đã được phê duyệt.

```dax
Imported Row Count =
    COUNTROWS ( Sales )

Missing Amount Rows =
    COUNTROWS (
        FILTER (
            Sales,
            ISBLANK ( Sales[NET_AMOUNT] )
                || ISBLANK ( Sales[COST_AMOUNT] )
        )
    )

Net USD =
    IF (
        [Imported Row Count] > 0 && [Missing Amount Rows] = 0,
        SUM ( Sales[NET_AMOUNT] ),
        BLANK ()
    )

Cost USD =
    IF (
        [Imported Row Count] > 0 && [Missing Amount Rows] = 0,
        SUM ( Sales[COST_AMOUNT] ),
        BLANK ()
    )

Margin USD =
    IF (
        [Imported Row Count] > 0 && [Missing Amount Rows] = 0,
        [Net USD] - [Cost USD],
        BLANK ()
    )

Margin Rate =
    DIVIDE ( [Margin USD], [Net USD] )

Document Count =
    DISTINCTCOUNT ( Sales[DOC_KEY] )

Customer Count =
    DISTINCTCOUNT ( Sales[CUSTOMER_KEY] )
```

Định dạng `Margin Rate` là phần trăm, nhưng giá trị nền của toàn phạm vi là 1/3. Không nhân thêm 100 rồi tiếp tục đặt định dạng phần trăm. Không đổi `Margin Rate` thành cột chứa tỷ lệ dòng rồi chọn `Sum`.

[DIVIDE](https://learn.microsoft.com/en-us/dax/divide-function-dax) cho phép giữ kết quả BLANK khi mẫu bằng 0 nếu không chỉ định giá trị thay thế. Sự lựa chọn này phù hợp hợp đồng của bài; nó không tự tạo cờ “thiếu dữ liệu”. Cờ chất lượng và số dòng vẫn phải hiển thị hoặc có trong bằng chứng kiểm.

`DISTINCTCOUNT` có cách xử lý BLANK riêng. Trước khi dùng hai measure đếm, fixture yêu cầu khóa không rỗng và duy nhất đúng grain ở tầng tương ứng. Nếu khóa bị thiếu, chặn nghiệm thu; đừng để BLANK thành một “khách hàng” hợp lệ. [COUNTROWS](https://learn.microsoft.com/en-us/dax/countrows-function-dax) trên tập rỗng trả BLANK trong DAX, nên trạng thái không có dòng cần đọc cùng ngữ cảnh, không đánh đồng với dòng giao dịch giá trị 0. [ISBLANK](https://learn.microsoft.com/en-us/dax/isblank-function-dax) được dùng để nhận diện thành phần thiếu trong cổng chất lượng; nó không quyết định thay tính đầy đủ của khóa hoặc độ phủ nguồn.

### 7.2. Ma trận đầu ra cần kiểm

| Ngữ cảnh mô hình học tập | Dòng | NET | COST | MARGIN | Tỷ lệ | Chứng từ | Khách |
|---|---:|---:|---:|---:|---:|---:|---:|
| P1 | 3 | 280 | 210 | 70 | 25% | 3 | 3 |
| P2 | 3 | 230 | 130 | 100 | 43.478261% | 3 | 3 |
| P3 | 2 | 90 | 60 | 30 | 33.333333% | 2 | 2 |
| Bỏ chiều sản phẩm | 8 | 600 | 400 | 200 | 33.333333% | 7 | 4 |
| Chỉ L06 | 1 | 0 | 0 | 0 | BLANK, mẫu 0 | 1 | 1 |
| Biến thể L04 thiếu COST, toàn phạm vi | 8 | BLANK theo cổng | BLANK | BLANK | BLANK | 7 | 4 |

Trong biến thể cuối, số khóa vẫn có thể đếm được. Không vì các số đếm đúng mà công bố bộ tiền chưa đủ. Nếu cần trình bày phần tiền đã biết, tạo nhãn đo riêng và không đặt nó cạnh chữ “đã duyệt” mà không có cảnh báo.

### 7.3. Tại sao “Don’t summarize” chưa giải mọi việc?

Thiết lập này có thể tránh một số phép tổng hợp ngoài ý muốn trên cột nhập. Nó không khôi phục các khóa đã bị mất khi nguồn trả ba số distinct; không tạo denominator cho cột tỷ lệ; không kiểm dòng trùng và cũng không khôi phục ngoại lệ aggregation của BW.

Nếu nghiệp vụ muốn tỷ lệ chung nhưng đầu vào chỉ có tỷ lệ từng nhóm, đầu vào chưa đủ. Phải nhận thêm tử/mẫu hoặc một measure tổng do nguồn tính trong cùng ngữ cảnh. Đổi kiểu hiển thị hoặc ẩn grand total chỉ che phần chưa trả lời, không hoàn thành yêu cầu.

Một total không bằng tổng các tỷ lệ sản phẩm là đúng trong case này. Nếu người dùng thực sự yêu cầu tổng của các tỷ lệ vì một lý do nghiệp vụ khác, cần đặt tên và định nghĩa chỉ tiêu mới, không đổi âm thầm nghĩa của “Tỷ lệ biên toàn kỳ”.

## 8. Kiểm riêng số đo tồn theo ngày chốt

### 8.1. Fixture tồn tách biệt với bảng giao dịch

Đây là tập dữ liệu độc lập, không join vào tám dòng bán hàng chỉ bằng PRODUCT vì sẽ nhân dòng theo cả giao dịch và ngày. Tất cả thuộc A100, cùng snapshot S1 và đơn vị EA. Khóa gồm công ty, sản phẩm và ngày chốt; mỗi tổ hợp đúng một dòng.

| AS_OF_DATE | PRODUCT | STOCK_QTY |
|---|---|---:|
| 2026-11-29 | P1 | 45 |
| 2026-11-29 | P2 | 25 |
| 2026-11-29 | P3 | 10 |
| 2026-11-30 | P1 | 10 |
| 2026-11-30 | P2 | 40 |
| 2026-11-30 | P3 | 20 |

Yêu cầu là tồn tại cuối ngày 30/11: 10 + 40 + 20 = 70 EA. Tổng ngày 29/11 là 80 EA. Cộng hai ngày thành 150 EA không trả lời tồn cuối ngày. `MAX(STOCK_QTY)` là 45, còn `MAX` của hai tổng ngày là 80; cả hai đều không phải 70.

Không sửa bằng cách chọn hàm tên “Last” khi chưa biết nó lấy dòng cuối theo thứ tự nào, trên chiều thời gian nào và giữ filter nào. Với fixture này, quy tắc đơn giản và minh bạch là lọc đúng ngày chốt đã yêu cầu, kiểm đủ P1/P2/P3 rồi cộng trong ngày. Với non-cumulative key figure thật của BW, phải đọc đúng quy tắc nguồn, không thay bằng phép cộng snapshot tự dựng.

### 8.2. Ngoại lệ thiếu snapshot đúng ngày

Biến thể độc lập: thiếu dòng P3 ngày 30/11. Kết quả còn 10 + 40 = 50 EA, nhưng đó không phải tồn đầy đủ của ba sản phẩm tại ngày chốt. Không được xem thiếu dòng như tồn 0.

Nếu tự lấy “ngày mới nhất của từng sản phẩm”, P3 lấy 10 từ ngày 29/11 và tổng thành 60. Đây là dữ liệu của các ngày khác nhau, không đúng hợp đồng ngày chốt chung. Chỉ được dùng cách mang tồn sang ngày sau khi có chính sách được chấp thuận, độ tươi và trạng thái dữ liệu phù hợp; không tự thêm chính sách để làm báo cáo có số.

Hồ sơ ngoại lệ cần mã sản phẩm, ngày cần có, snapshot, số dòng thực, phạm vi phép đọc và quy tắc hiện hành. Không cần xuất toàn bộ lịch sử tồn nếu những thông tin tối thiểu đó đủ để chủ dữ liệu xử lý.

### 8.3. Không thay thế chứng minh bằng một ví dụ tình cờ khớp

Nếu một bộ dữ liệu khác có tồn ngày 29 bằng tồn ngày 30, dùng `MAX` tổng ngày có thể tình cờ bằng tồn cuối kỳ. Vì vậy, bộ kiểm phải có ca số tồn tăng và giảm, ít nhất một sản phẩm đổi theo hướng khác, và ca thiếu ngày cuối.

Trong fixture đã cho, P1 giảm từ 45 xuống 10, P2 tăng từ 25 lên 40, P3 tăng từ 10 lên 20. Tập này buộc người kiểm phân biệt đúng ngày cuối với giá trị lớn nhất và phép cộng theo thời gian.

## 9. Kiểm định dạng, làm tròn và các hành vi nguồn khác

### 9.1. Định dạng không phải công thức

Ghi lại đơn vị hiển thị, scale, số lẻ và phần trăm ở visual. NET = 600 USD có thể được trình bày là 0.6 nếu nhãn là nghìn USD, nhưng phải đối chiếu giá trị nền và nhãn đơn vị trước khi nói thiếu 599.4. Ngược lại, một nhãn USD không chứng minh các giá trị đã cùng loại tiền.

Trong lượt chính, toàn bộ giá trị là USD đầy đủ. Dòng EUR ở ranh giới không được cộng vào USD. Nếu cố bỏ currency, con số thuần 680 không có đơn vị tiền hợp lệ cho hợp đồng này; không dùng nó làm chuẩn cho grand total.

### 9.2. Chốt cấp làm tròn

Biến thể số học riêng: có bốn khoản 0.005 USD, hợp đồng yêu cầu cộng số chính xác rồi làm tròn half-up đến hai chữ số. Tổng nền là 0.020, kết quả cuối là 0.02 USD. Nếu làm tròn riêng từng khoản dương thành 0.01 trước cộng, kết quả là 0.04 USD.

Không lấy dung sai 0.02 để chấp nhận hai chính sách khác nhau. Trước hết xác nhận chỉ tiêu đã ghi nhận ở cấp dòng hay là giá trị tính toán, quy tắc làm tròn và điểm công bố. Với ca thật, còn phải xác nhận phiên bản công cụ, kiểu thập phân và quy tắc cho giá trị âm; ví dụ dương này không khẳng định mọi engine có cùng chế độ mặc định.

Lượt chính dùng các số nguyên để tách lỗi aggregation khỏi lỗi làm tròn. Khi đã sửa aggregation, bổ sung bộ thập phân và ranh giới âm/0 vào kiểm hồi quy, không coi số nguyên khớp là bằng chứng đầy đủ cho tiền thập phân.

### 9.3. Tính cục bộ trong công cụ SAP có thể không đi qua giao diện

Theo [Implementation details của SAP BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details), một số local calculations trên BEx Query không xuất hiện qua giao diện theo cùng cách như trên công cụ SAP. Vì vậy, nếu màn hình SAP đang hiện lũy kế còn tập nhập là số cơ sở, cần xác nhận chính xác hai định nghĩa trước khi tái tạo phép tính.

Không đồng nhất local calculation với công thức nguồn được bảo đảm hỗ trợ. Ghi rõ nơi thực hiện, thứ tự theo thời gian, chiều phân tích và filter. Nếu cần lũy kế, phải kiểm từ từng kỳ đến tổng và xem lại khi đổi thứ tự/khoảng kỳ; không cộng một cột đã lũy kế lần nữa.

### 9.4. Tầng nguồn cũng có phép tổng hợp theo truy vấn tiêu thụ

[Working with Aggregation Nodes của SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14) là tài liệu nền để đọc grain và vị trí tính trong calculation view. Bài học áp dụng ở đây: trước khi quy lỗi cho visual, kiểm xem R1 thay đổi ra sao khi yêu cầu một tập chiều khác.

Nếu nguồn đã tính sai cấp, công thức cục bộ đúng tên cũng có thể cho số sai. Nếu nguồn đúng theo ba sản phẩm mà cache nạp thêm subtotal, lỗi không thuộc aggregation node. Giữ bridge nhiều tầng thay vì đoán theo sản phẩm đang sử dụng.

## 10. Oracle tham chiếu không cần kết nối SAP

Đoạn JavaScript dưới đây chỉ tính trên hằng số tổng hợp, không đọc mạng, không ghi file và không dùng credential. Có thể chạy trong một JavaScript runtime được phép để kiểm lại số học. Nó không thay cho kiểm thử DAX, Excel, connector hoặc hệ thống SAP.

```javascript
const base = [
  ["L01","D001","P1","C01",120,90,2],
  ["L02","D001","P2","C01",80,40,1],
  ["L03","D002","P1","C02",200,150,4],
  ["L04","D003","P2","C02",50,20,1],
  ["L05","D004","P1","C03",-40,-30,-1],
  ["L06","D005","P3","C01",0,0,0],
  ["L07","D006","P3","C04",90,60,3],
  ["L08","D007","P2","C03",100,70,2]
].map(([id,doc,product,customer,net,cost,qty]) =>
  ({id,doc,product,customer,net,cost,qty}));

function control(rows) {
  const sum = key => rows.reduce((n,r) => n + r[key], 0);
  const missing = rows.filter(r => r.net === null || r.cost === null).length;
  const net = missing ? null : sum("net");
  const cost = missing ? null : sum("cost");
  const margin = missing ? null : net - cost;
  return {
    rows: rows.length,
    lineKeys: new Set(rows.map(r => r.id)).size,
    docs: new Set(rows.map(r => r.doc)).size,
    customers: new Set(rows.map(r => r.customer)).size,
    missing,
    net, cost, margin,
    ratio: missing || rows.length === 0 || net === 0 ? null : margin / net,
    qty: sum("qty")
  };
}
function requireEqual(actual, expected, label) {
  if (actual !== expected) throw new Error(label + ": " + actual);
}
const total = control(base);
requireEqual(total.rows, 8, "rows");
requireEqual(total.net, 600, "net");
requireEqual(total.cost, 400, "cost");
requireEqual(total.docs, 7, "docs");
requireEqual(total.customers, 4, "customers");
requireEqual(total.qty, 12, "qty");
console.log("BASE", total);
for (const product of ["P1","P2","P3"]) {
  console.log(product, control(base.filter(r => r.product === product)));
}
const noZero = base.filter(r => r.id !== "L06");
requireEqual(control(noZero).net, 600, "lost-zero net");
requireEqual(control(noZero).docs, 6, "lost-zero docs");
const compensated = base.map(r => ({...r,
  net: r.net + (r.id === "L01" ? 20 : r.id === "L03" ? -20 : 0)
}));
requireEqual(control(compensated).net, 600, "compensated net");
const absDelta = compensated.reduce((s,r,i) => s + Math.abs(r.net-base[i].net),0);
requireEqual(absDelta, 40, "absolute row delta");
const fanout = base.flatMap(r => r.product === "P1" ? [{...r},{...r}] : [{...r}]);
requireEqual(control(fanout).rows, 11, "fanout rows");
requireEqual(control(fanout).net, 880, "fanout net");
requireEqual(control(fanout).cost, 610, "fanout cost");
console.log("INDEPENDENT_CASES", {
  lostZero: control(noZero),
  compensated: control(compensated),
  absDelta,
  fanout: control(fanout)
});
```

Cấu trúc nhỏ này cố ý dùng số nguyên để tránh lẫn sai số dấu phẩy động vào bài toán aggregation. Nó kiểm số học, không xác nhận việc nguồn đã cấp đủ dữ liệu hay công thức DAX sẽ chạy trên một storage mode cụ thể. Với tập rỗng, các tổng số học của hàm có thể là 0 do cách viết JavaScript, khác cách một hàm DAX trả BLANK; `rows` phải đi cùng kết quả và không dùng output này để áp đặt semantics runtime.

## 11. Sản phẩm mẫu: hồ sơ sửa và nghiệm thu đã điền

### 11.1. Trường hợp ban đầu

Nhóm nhận ba dòng tổng theo sản phẩm trong phương án B. Doanh thu 280/230/90 và giá vốn 210/130/60 đều đúng với R0. Visual dùng `SUM` của cột tỷ lệ và `SUM` của cột khách distinct nên total lần lượt khoảng 101.811594% và 8. Đây là lỗi tái tổng hợp phía ngoài được tái hiện bằng dữ kiện đã biết, không phải kết luận rằng một nguồn SAP thực đang sai.

### 11.2. Quyết định sửa theo loại đầu vào

| Quyết định | Lý do | Bằng chứng phải giữ |
|---|---|---|
| Giữ NET và COST như thành phần cộng được, tính lại biên/tỷ lệ theo nhóm hiện tại | Không cộng phần trăm hoặc dùng trọng số đều theo sản phẩm | Bảng sản phẩm và total 600/400/200, tỷ lệ 1/3 |
| Không công bố distinct tổng từ ba số 3/3/2 | Tập chồng lấn đã bị mất, không suy ra được số tổng | Tổng nguồn cùng ngữ cảnh hoặc khóa được phép để tính lại |
| Dùng phương án A cho phần kiểm chi tiết của bài | Cần chứng minh cả L06 giá trị 0 và lỗi bù trừ trong cùng P1 | Đủ L01–L08, khóa duy nhất, delta theo khóa |
| Tách snapshot tồn khỏi fact bán hàng và chốt ngày 30/11 | Hai fact khác grain; join thô tạo nhân dòng, cộng thời gian sai nghĩa | Sáu dòng snapshot, đủ ba sản phẩm đúng ngày, tồn 70 EA |

Không yêu cầu trích chi tiết thật nếu vai trò hiện tại không được phép xem. Nếu chỉ được dùng kết quả tổng, nhận một measure tổng được phê duyệt và ghi giới hạn độ sâu đối chiếu. Thiếu quyền không được giải bằng cách dùng credential của người khác hoặc mở rộng truy cập.

### 11.3. Kết quả kỳ vọng sau sửa

| Mục | Kết quả fixture đã xác định | Kết luận được phép |
|---|---|---|
| Dữ liệu chính | 8 dòng, 8 khóa dòng, 7 chứng từ, 4 khách | Phạm vi học tập đủ theo bảng đã công bố |
| Bộ tiền | 600/400/200 USD; không dòng tiền thiếu | Phép tính tham chiếu nhất quán |
| Tỷ lệ | Tính lại ở mỗi ngữ cảnh; total = 1/3 | Không lấy tổng/AVG của tỷ lệ con |
| Ngoại lệ riêng L04 thiếu COST | Chưa công bố bộ tiền; có một dòng thiếu | Cổng chất lượng có thể phát hiện ca này |
| Tồn | Đủ P1/P2/P3 ngày 30/11, tổng 70 EA | Không cộng hai ngày hoặc chọn MAX |
| Runtime | Chưa chạy SAP, connector, Excel hay DAX engine | Không ghi “hệ thống thực đã PASS” |

Các bước kiểm sau sửa phải lặp lại ở ít nhất ba bố cục: theo sản phẩm, theo chứng từ và bỏ hai chiều này. Với mô hình nhiều chiều thật, bổ sung các drill path mà báo cáo sử dụng; một total khớp không bảo đảm mọi lát dữ liệu đều đúng.

### 11.4. Mẫu bằng chứng một ca kiểm

```text
CASE_ID: AGG05-COMPENSATING-01
DATA: fixture SYN/100/0L/A100/2026/011/USD/POSTED/S1
INPUT_VARIANT: L01.NET=140; L03.NET=180; các dòng khác như gốc
REFERENCE: bảng L01–L08 của bài; NET L01=120 và L03=200
EXPECTED: không đạt mức dòng dù NET tổng=600 và P1.NET=280
OBSERVATION_EXPECTED: delta L01=+20, L03=-20, tổng abs delta=40 USD
CONCLUSION: giữ ngoại lệ, chưa chấp nhận chi tiết; không sửa chứng từ nguồn
EVIDENCE_LIMIT: tính trên fixture; chưa có log thực thi connector/BI/SAP
```

Trên hệ thống thật, hồ sơ thêm đối tượng nguồn/phiên bản, câu truy vấn hoặc công thức, bộ lọc có hiệu lực, phiên bản mô hình, thời điểm refresh, danh tính/phạm vi quyền được xác nhận và kết quả thực tế. Chỉ giữ dữ liệu cần thiết để tái lập lỗi; che thông tin nhạy cảm và chia sẻ cho đúng người phụ trách.

### 11.5. Nghiệm thu đầu-cuối theo hợp đồng

Sản phẩm của case gồm hợp đồng AGG-05/S1, bảng khóa và số chuẩn mục 4, bridge mục 5, measure Import mục 7, oracle mục 10 cùng hồ sơ 11.1–11.4. Với phương án A, bảng đầu ra mục 7.2 là ma trận cần so ở từng ngữ cảnh; với phương án B, giữ phép tính tiền/tỷ lệ và nhận distinct tổng từ bằng chứng nguồn phù hợp thay vì suy từ ba số đếm. Bảng dưới chốt quyết định cho các ca độc lập:

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| Tám dòng gốc, phương án A, cùng A100/011/USD/S1 và phạm vi U_A | So khóa hai chiều, từng giá trị rồi sản phẩm/chứng từ/tổng | Đúng 8 khóa một lần, 7 chứng từ, 4 khách; 600/400/200 USD, tỷ lệ 1/3 và các nhóm khớp mục 4.3–4.4. Chỉ chấp nhận logic fixture trong độ sâu bằng chứng đã có |
| Ba dòng sản phẩm đầy đủ, cùng phạm vi của phương án B | Tính tổng NET/COST và xét thông tin dùng cho distinct | Tiền/tỷ lệ vẫn tính được thành 600/400/200 và 1/3; distinct tổng chưa được công bố chỉ từ 3/3/2. Ghi rõ giới hạn nếu chưa có tổng nguồn hoặc tập khóa được phép |
| Biến thể riêng L01.NET=140 và L03.NET=180 | So theo từng khóa và chứng từ trước khi chấp nhận total | Từ chối mức chi tiết: delta +20/−20, abs delta 40 USD dù P1 và total khớp. Giữ bằng chứng hai khóa, không sửa số nguồn |
| Biến thể riêng thiếu snapshot P3 ngày 30/11, các snapshot khác nguyên gốc | So ma trận sản phẩm cần có tại đúng ngày chốt | Chưa đạt độ phủ; 50 EA chỉ là phần quan sát. Không công bố 70, không fallback thành 60, không thay thiếu bằng 0 |

Một hồ sơ sau sửa chỉ được ghi runtime đạt khi có actual và bằng chứng của chính đường đọc được phép. Chưa chạy SAP/Excel/DAX thì giữ trạng thái đó cạnh kết luận, dù oracle số học đã đạt. Nếu ca thiếu COST ở mục 6.8 xuất hiện, áp dụng cổng bộ tiền BLANK và lưu ngoại lệ trước khi thử tiếp, không dùng số tham chiếu 400 để điền đè vào actual.

## 12. Bộ kiểm hồi quy tối thiểu

| Mã ca | Thay đổi độc lập | Kỳ vọng cần chứng minh |
|---|---|---|
| T01 | Lát gốc tám dòng | Khớp bộ số ở cả dòng, sản phẩm, chứng từ và tổng |
| T02 | Đổi NET sang COUNT trên bảng đủ dữ liệu | Phát hiện 8 là số giá trị, không phải 600 USD |
| T03 | Đổi NET sang AVERAGE | Phát hiện 75 là bình quân dòng, không phải tổng |
| T04 | Cộng tỷ lệ ba sản phẩm | Từ chối khoảng 101.811594%; tổng đúng là 1/3 |
| T05 | Bình quân tỷ lệ ba sản phẩm | Từ chối khoảng 33.937198%; không dùng trọng số đều |
| T06 | Cộng distinct theo sản phẩm | Phát hiện khách 8 khác 4 và chứng từ 8 khác 7 |
| T07 | Nhập thêm dòng subtotal 600/400 | Phát hiện 9 dòng và bộ tiền 1200/800/400 |
| T08 | Nhân riêng P1 do bảng tên | Phát hiện 11 dòng và bộ tiền 880/610/270 |
| T09 | L01 tăng 20, L03 giảm 20 | Tổng và P1 khớp nhưng abs delta dòng là 40 |
| T10 | Bỏ L06 | Tiền khớp nhưng còn 7 dòng/6 chứng từ |
| T11 | COST của L04 thiếu | Có một dòng thiếu; không công bố bộ tiền đầy đủ |
| T12 | Chỉ giữ L06 | Một dòng hợp lệ bằng 0; tỷ lệ chưa xác định |
| T13 | Chọn một sản phẩm không có trong fixture | Trạng thái không có dòng, không giả một giao dịch 0 |
| T14 | Thử nạp bốn dòng ranh giới | Chứng minh điều kiện chính loại từng dòng đúng lý do |
| T15 | Cộng hai ngày snapshot tồn | Từ chối 150; ngày 30/11 đúng là 70 EA |
| T16 | Thiếu P3 ngày 30/11 | Báo độ phủ chưa đạt; không lấp bằng 0 hay tồn ngày trước |
| T17 | Bộ thập phân 4 × 0.005 | Theo hợp đồng tổng trước round là 0.02, không phải 0.04 |
| T18 | Chỉ đổi bố cục hiển thị | Giải thích lại total theo ngữ cảnh, không giữ một scalar cũ trái filter |

Một ca được đánh dấu đạt chỉ khi có expected, actual và bằng chứng cùng ngữ cảnh. Bộ số trong bài là expected; việc đã tính đúng bằng JavaScript không tự điền actual của Power BI hoặc SAP.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| NET total thành 8 hoặc 75 thay 600 USD | Trường bị đếm do kiểu văn bản hoặc bị lấy bình quân; đại lượng đã đổi nghĩa | Kiểm kiểu và lỗi chuyển đổi tại R2, đọc aggregation tại R3; sửa bản thử rồi so lại 280/230/90 và tám khóa |
| Cộng hoặc AVG tỷ lệ sản phẩm | Tỷ lệ không cộng được; trọng số đều cho khoảng 101.811594% hoặc 33.937198% | Tính (SUM NET − SUM COST)/SUM NET trong đúng ngữ cảnh; total fixture là 1/3, mẫu 0 giữ chưa xác định |
| Cộng distinct 3/3/2 thành 8 | Các tập khách/chứng từ chồng lấn; ba số đếm không giữ quan hệ giao nhau | Dùng khóa đầy đủ được phép hoặc tổng nguồn cùng ngữ cảnh; không thay bằng MAX hay lấy tài khoản rộng quyền |
| Cộng cả subtotal và tám dòng chi tiết | Hai grain cùng đóng góp lại một giá trị; tiền thành 1200/800/400 dù tỷ lệ vẫn đúng | Phân loại ROW_KIND theo hợp đồng, giữ cấp chi tiết không chồng lấn; so subtotal như bằng chứng riêng |
| Chữa fan-out bằng AVG hoặc SUM DISTINCT tiền | Join tên làm P1 xuất hiện hai lần; thay hàm không sửa quan hệ và có thể mất giao dịch hợp lệ | Sửa quan hệ/phạm vi/ngôn ngữ trong bản thử; kiểm mỗi L01–L08 một lần trước khi nhận tổng 600/400/200 |
| Total khớp nên bỏ kiểm mất dòng 0 hoặc bù trừ | L06 không góp tiền, còn +20/−20 bù nhau trong P1; biểu đồ không bộc lộ độ phủ hay giá trị từng khóa | So tập khóa, tần suất và amount; kiểm D005 còn tồn tại và abs delta dòng phải 0 khi đủ điều kiện so |
| Xem COST thiếu là 0 rồi công bố biên 220 | Phép tổng phần biết 380 che mất COST L04; bộ tiền chưa đủ dữ kiện | Giữ cờ thiếu và khóa L04, chặn bộ tiền đã duyệt; tách tổng phần biết phục vụ điều tra |
| Cộng ngày tồn hoặc chọn MAX làm tồn ngày cuối | Snapshot không cộng qua thời gian; 150, 45 hoặc 80 không phải tồn ngày 30/11 | Chốt ngày, kiểm đủ P1/P2/P3 rồi nhận 70 EA; thiếu ngày cuối phải giữ ngoại lệ, không mang số cũ sang |
| Dùng nhãn USD hoặc định dạng % để xác nhận measure | Định dạng không sửa dữ liệu, scale hay ngữ cảnh; có thể trộn tiền hoặc nhân 100 hai lần | So giá trị nền và đơn vị; giữ tỷ lệ 1/3 trước format, không gộp dòng EUR vào USD |
| Áp DAX Import hay Don’t summarize cho mọi đường SAP | BW DirectQuery có giới hạn riêng; setting không khôi phục khóa/tử mẫu đã mất | Xác định object/connector/mode, đối chiếu tài liệu và measure nguồn; kiểm lại đúng đường tiêu thụ thay vì tuyên bố công thức dùng chung |

## Bài thực hành

### Bài 1. Tổng nào được cộng?

Từ ba dòng P1/P2/P3 ở mục 4.3, tính doanh thu, giá vốn, biên tiền, tỷ lệ kỳ, số khách và số chứng từ toàn phạm vi. Với từng cột, nêu tại sao cộng được hoặc tại sao phải tính lại. Nếu chỉ được nhận ba dòng tổng hợp mà không có mục 4.1, chỉ tiêu nào chưa đủ thông tin để kết luận?

### Bài 2. Chọn đúng điểm điều tra

Một báo cáo có ba dòng doanh thu 280/230/90, grand total doanh thu 600, số khách grand total 8 và tỷ lệ grand total khoảng 101.811594%. Hãy viết giả thuyết nguyên nhân có thể kiểm được và thứ tự lấy bằng chứng R0–R3. Không yêu cầu sửa hệ thống nguồn khi chưa có chênh ở đầu ra nguồn.

### Bài 3. Có thể nghiệm thu bằng total không?

Xét riêng biến thể L01 = 140 và L03 = 180. Tính NET của P1, NET toàn phạm vi, delta từng khóa và tổng trị tuyệt đối delta. Đề xuất một bố cục kiểm khác ngoài sản phẩm có thể làm lỗi xuất hiện. Nêu rõ kết luận chưa được phép đưa ra.

### Bài 4. Đếm đúng khi mất dòng 0

L06 bị mất sau khi nạp. Tính lại số dòng, số chứng từ, số khách, bộ tiền và số dòng của P3. Vì sao kiểm tổng tiền cộng tỷ lệ vẫn chưa bắt được lỗi? Nếu dữ liệu nhập chỉ còn grain sản phẩm, cần thêm bằng chứng nào?

### Bài 5. Tồn cuối kỳ

Từ sáu dòng snapshot, tính tồn ngày 29/11, tồn ngày 30/11, tổng hai ngày, MAX của cột QTY và MAX của hai tổng ngày. Với biến thể thiếu P3 ngày 30/11, giải thích vì sao cả 50 và 60 đều không đủ để công bố tồn đầy đủ tại ngày chốt theo hợp đồng.

### Bài 6. Sửa thiếu tiền mà không che dữ liệu thiếu

COST L04 là NULL. Tính tổng phần giá vốn đã biết và biên tiền mà một công thức ngây thơ sẽ trả. Nêu output hợp lệ của cổng chất lượng trong mục 7 và thiết kế ít nhất ba bằng chứng cần giữ để chuyển điều tra. Không đề xuất đổi NULL thành 0 hoặc bỏ dòng.

### Bài 7. Tổng hợp hợp lệ từ dữ liệu đã gộp

Một đầu ra theo sản phẩm có đúng ba dòng, đầy đủ, không chồng lấn, cùng USD/S1, chỉ gồm NET và COST. Giải thích có thể tính lại tỷ lệ chung hay không. Nếu thêm hai cột số khách distinct và phần trăm đã làm tròn, có thể suy tổng khách bằng MAX hoặc tỷ lệ bằng AVG để khỏi xin thêm dữ liệu không?

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1.** NET = 600, COST = 400, MARGIN = 200 USD, tỷ lệ = 200/600 = 1/3. Số khách là 4 và chứng từ là 7 khi hợp đúng tập khóa từ dữ liệu chi tiết. Hai cột tiền cộng được vì nhóm sản phẩm loại trừ nhau, đủ cùng phạm vi; biên tiền cộng được cùng điều kiện. Tỷ lệ phải tính lại từ tử/mẫu. Distinct không cộng được vì C01/C02/C03 và D001 chồng lấn. Chỉ có ba dòng số đếm thì không đủ thông tin để xác định số distinct tổng; không thể khẳng định bằng 4/7 nếu không có bằng chứng thêm.

**Bài 2.** Các con số khớp dấu hiệu cộng tỷ lệ và cộng distinct của ba nhóm. Đây là giả thuyết mạnh từ dữ kiện, không phải kết luận chỉ dựa tên cột. Đọc hợp đồng/expected R0; xác nhận R1 đúng ba dòng ở grain sản phẩm, không subtotal; kiểm R2 không nhân dòng; đọc field/formula R3. Giữ NET/COST để tính tỷ lệ; với khách, cần tổng nguồn cùng phạm vi hoặc tập khóa được phép. Nếu R1 đúng, chưa có căn cứ nói SAP làm sai tổng khách của hệ thống.

**Bài 3.** P1 vẫn 280, NET tổng vẫn 600. L01 delta +20, L03 delta -20; net delta 0, abs delta 40 USD. Kiểm theo chứng từ thấy D001 220 thay 200, D002 180 thay 200; theo khách cũng thấy phân bổ đổi. Từ chối nghiệm thu chi tiết; không nói công thức nguồn, trích xuất hay người dùng nào gây lỗi khi chưa có bằng chứng điểm biến đổi đầu tiên.

**Bài 4.** Còn 7 dòng, 6 chứng từ, 4 khách, NET/COST/MARGIN 600/400/200, P3 còn một dòng. L06 không đóng góp tiền nên tổng và tỷ lệ không đổi; khách C01 còn ở P1/P2 nên distinct khách cũng không đổi. Cần tập khóa hoặc số dòng đóng góp theo grain nguồn, kèm bằng chứng riêng D005 nếu được phép. Không so số dòng visual sản phẩm với số dòng chứng từ như cùng một đại lượng.

**Bài 5.** Ngày 29 = 80, ngày 30 = 70, cộng hai ngày = 150, MAX cột = 45, MAX tổng ngày = 80 EA. Thiếu P3 tại ngày chốt chỉ quan sát được 50, chưa đủ ba sản phẩm. Tự mang giá trị P3 hôm trước sang cho tổng 60 đã đổi sang hợp đồng ngày khác nhau; fixture không cho phép chính sách đó. Giữ ngoại lệ thiếu P3 và không công bố tồn đầy đủ.

**Bài 6.** Phần COST đã biết = 380, công thức ngây thơ trả biên 600−380 = 220. Cổng của bài ghi tám dòng, một dòng thiếu thành phần tiền và giữ bộ tiền đã duyệt BLANK; số khách/chứng từ vẫn có thể đếm nếu khóa đầy đủ. Bằng chứng tối thiểu gồm khóa L04/D003/10 và trường thiếu, ngữ cảnh SYN/A100/2026/011/USD/S1, giá trị tham chiếu 20 cùng nguồn xác nhận, bước dữ liệu đầu tiên quan sát NULL và công thức của measure. Phải phân biệt NULL đã có ở nguồn với NULL phát sinh do biến đổi; chưa tự gán nguyên nhân.

**Bài 7.** Có thể tính NET/COST chung rồi lấy (600−400)/600 vì giữ đủ thành phần cộng được, cùng phạm vi và không chồng lấn. Không cần tỷ lệ dòng đã làm tròn. Không thể suy tổng khách bằng MAX(3,3,2)=3 hoặc SUM=8; tập khóa có thể chồng lấn nhiều cách. AVG tỷ lệ cũng không phải tỷ lệ của tổng. Nếu thiếu thành phần hay phạm vi không đầy đủ thì chưa dùng được kết luận tỷ lệ trên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao COUNTROWS bằng 3 ở R1 và SOURCE_LINE_COUNT tổng bằng 8 có thể cùng đúng?
2. Một grand total khác tổng các tỷ lệ đang thấy có nhất thiết là lỗi hiển thị không?
3. Vì sao Don’t summarize không tạo lại distinct tổng từ các số đếm theo nhóm?
4. BLANK của mẫu số 0, BLANK do thiếu thành phần tiền và không có dòng cần được phân biệt thế nào?
5. Vì sao không tính delta dòng bằng cách gộp tổng của một khóa trùng rồi trừ phía tham chiếu?
6. Kết quả oracle JavaScript khớp có đủ xác nhận measure DAX trên BW DirectQuery đã chạy đúng không?
7. Nếu nguồn hiện tại đã sang S2 nhưng cache vẫn S1, có nên nới dung sai để nghiệm thu hay lấy tài khoản rộng hơn để so đủ dòng không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra 1–7</summary>

1. Hai số đo khác grain: ba là số nhóm sản phẩm đã nạp, tám là số dòng nguồn đóng góp trong các nhóm không chồng lấn. Cần nhãn, grain và hợp đồng độ phủ để không so chúng như cùng một đại lượng.
2. Không. Với tỷ lệ biên của bài, total phải tính lại từ biên tiền và doanh thu trong ngữ cảnh tổng. Tổng hoặc trung bình đều các tỷ lệ sản phẩm trả lời câu hỏi khác, nên ép total bằng chúng mới là sai nghĩa.
3. Thiết lập hiển thị không bổ sung thông tin về các tập khóa chồng lấn. Cần tổng nguồn hoặc tập khóa phù hợp được phép; ba số distinct vẫn có thể thuộc nhiều cấu hình giao nhau khác nhau.
4. Đó là ba nguyên nhân khác nhau dù ô có thể cùng trống: có dòng nhưng phép chia chưa xác định; có dòng nhưng bộ tiền chưa đủ; hoặc không có dòng trong phạm vi. Đọc cùng số dòng, số thiếu, điều kiện mẫu và trạng thái công bố thay vì đổi hết thành 0.
5. Khóa trùng chưa tạo một cặp một-một hợp lệ. Tổng của nhiều dòng có thể che fan-out hay sai lệch; phải phân loại trùng, thiếu hoặc NULL trước, rồi mới tính delta của cặp đủ điều kiện.
6. Không. Oracle chỉ kiểm logic/số học trên hằng số, còn DAX có filter context và khả năng theo storage mode/connector. Runtime đó chưa chạy; phải giữ giới hạn, đối chiếu tài liệu và kiểm riêng trong sandbox được phép.
7. Không làm cả hai. Hai ảnh chụp hoặc hai phạm vi quyền khác nhau chưa là phép so cùng điều kiện. Thu bằng chứng cùng mốc và phạm vi đã được cấp, hoặc ghi chưa so được cùng lý do; không đổi quyền hay dung sai để làm số giống nhau.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt AGG-05/S1, nguồn/client/ledger, A100, năm 2026/kỳ 011, POSTED, USD và phạm vi U_A mô phỏng.
- [ ] R0–R3 ghi đối tượng, snapshot, grain và điểm khác biệt đầu tiên; không suy tầng lỗi chỉ từ tên sản phẩm.
- [ ] Khóa dòng/chứng từ/khách đầy đủ, không NULL; trùng/thiếu/thừa được tách trước khi tính delta dòng.
- [ ] Phương án A giữ đúng L01–L08 mỗi khóa một lần, gồm L06 bằng 0 và L05 có dấu âm.
- [ ] Các nhóm sản phẩm và chứng từ khớp mục 4; total đạt 600/400/200 USD, 7 chứng từ và 4 khách theo bằng chứng đủ sâu.
- [ ] Tỷ lệ tính lại từ tử/mẫu, không SUM/AVG phần trăm; L06 riêng giữ mẫu 0 khác với không có dòng.
- [ ] Phương án B không tự suy distinct tổng từ ba số đếm; giới hạn hoặc tổng nguồn được ghi rõ.
- [ ] DAX chỉ được trình bày cho fixture Import; trạng thái COUNTROWS/BLANK và khóa đếm đã được kiểm theo hợp đồng.
- [ ] Ca subtotal, fan-out, mất dòng 0 và bù trừ đều bị phát hiện bằng kiểm tra thích hợp; không chỉ so total.
- [ ] Ca COST L04 thiếu chặn công bố bộ tiền; phần giá trị đã biết không được gắn nhãn đã duyệt.
- [ ] Tồn tách fact bán hàng, đúng ngày 30/11/đủ ba sản phẩm/70 EA; ca thiếu snapshot giữ ngoại lệ.
- [ ] Hồ sơ tách expected khỏi actual, giữ đúng currency/scale/rounding/quyền và nêu runtime chưa chạy; không sửa nguồn hoặc mở quyền để làm số khớp.

## 13. Kết luận nghiệp vụ phải đi cùng giới hạn bằng chứng

Sau một lần sửa, đầu ra hữu ích không chỉ là công thức mới. Cần một hồ sơ cho biết số đo nào đã kiểm, đúng ở những mức nào, phạm vi nào còn ngoại lệ và phép kiểm nào phải chạy lại khi đổi chiều, refresh, connector hoặc mô hình.

Với AGG-05/S1, có thể chứng minh trên dữ liệu học tập rằng tám dòng góp 600/400/200 USD, tỷ lệ kỳ là 1/3, có bảy chứng từ và bốn khách; tồn ngày chốt là 70 EA ở tập độc lập. Các ca cộng distinct, cộng tỷ lệ, subtotal lẫn chi tiết, nhân dòng, mất dòng 0 và bù trừ được phân biệt bằng những bằng chứng khác nhau.

Không suy từ đó rằng một tenant SAP, báo cáo Power BI hay workbook thật đã được nghiệm thu. Khi chưa có kết quả thực thi được phép, ghi rõ phần đã kiểm là số học và logic của fixture. Điều quan trọng là giữ nguyên nghĩa của chỉ tiêu và khả năng truy vết, không tìm một hàm tổng hợp duy nhất làm mọi ô trông hợp lý.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây mô tả hành vi sản phẩm và khái niệm tổng hợp. Fixture, phép tính kỳ vọng, quy tắc công bố và quy trình đối chiếu trong bài là thiết kế học tập tự xây dựng. Cần đọc đúng phiên bản/công cụ/connector và xác nhận khả năng của đường đọc cụ thể trước khi áp dụng.

1. [Microsoft Learn: Work with aggregates in Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/service-aggregates) — aggregate theo trường, kiểu dữ liệu và lựa chọn trên visual.
2. [Microsoft Support: Calculate values in a PivotTable](https://support.microsoft.com/en-us/excel/calculate-values-in-a-pivottable) — phân biệt cách tính theo loại nguồn và các summary function.
3. [Microsoft Learn: Import versus DirectQuery for SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery) — dữ liệu phẳng nhập cache và rủi ro tái tổng hợp chỉ tiêu không cộng được.
4. [Microsoft Learn: DirectQuery and SAP Business Warehouse](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw) — giới hạn riêng của mô hình/visual BW DirectQuery, không đánh đồng với nguồn quan hệ.
5. [Microsoft Learn: DISTINCTCOUNT](https://learn.microsoft.com/en-us/dax/distinctcount-function-dax) — đếm phân biệt, BLANK và tính không cộng được của distinct total.
6. [Microsoft Learn: DIVIDE](https://learn.microsoft.com/en-us/dax/divide-function-dax) — phép chia và kết quả khi mẫu bằng không.
7. [SAP Help: Exception Aggregation Last Value and Average](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a5dd3037df51cece10000000a42189b.html) — tổng hợp theo thời gian của số đo tồn; nội dung xác minh qua chỉ mục SAP chính thức.
8. [Microsoft Learn: Implementation details, SAP BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details) — khác biệt của giao diện, gồm local calculations; kiểm lại theo triển khai đang dùng.
9. [SAP Learning: Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14) — grain, aggregation và vị trí tính trong calculation view.
10. [Microsoft Learn: COUNTROWS](https://learn.microsoft.com/en-us/dax/countrows-function-dax) — số dòng theo ngữ cảnh và kết quả BLANK khi tập không có dòng.
11. [Microsoft Learn: ISBLANK](https://learn.microsoft.com/en-us/dax/isblank-function-dax) — kiểm tra giá trị BLANK cho cổng thiếu thành phần tiền.
