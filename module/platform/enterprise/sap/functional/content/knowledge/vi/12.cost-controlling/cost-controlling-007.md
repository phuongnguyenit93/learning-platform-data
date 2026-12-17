# Thiết lập sender, receiver, tracing factor và chu kỳ phân bổ

## 1. Mục tiêu và phạm vi

Một chu kỳ phân bổ đúng phải giải thích được bốn việc: lấy chi phí từ đâu, chuyển cho ai, dựa vào dữ liệu nào để chia và chạy cho phạm vi/kỳ nào. Chọn đúng tổng tiền nhưng sai tracing factor vẫn có thể làm từng bộ phận nhận sai chi phí.

Sau bài học, người học cần:

- Đặc tả cycle và segment trước khi nhập cấu hình.
- Xác định sender cost pool, phần được phân bổ và phần giữ lại.
- Chọn receiver và tracing factor có căn cứ.
- Tính trước tỷ lệ và số tiền từng receiver.
- Kiểm tra test run, live run, reversal và chạy lại theo giải pháp.
- Phát hiện chồng lấn nguồn, thiếu base, sai kỳ hoặc tính lặp.
- Lập bằng chứng từ dữ liệu gốc tới bút toán phân bổ.

Bài thuộc SAP Functional, tập trung Cost Controlling và đối chiếu FI/CO. Tình huống CO07 là dữ liệu giả định tự chứa, không lấy số từ bài khác và chưa được thực thi trên SAP.

SAP có các cơ chế phân bổ theo sản phẩm, edition và release. Bài dùng khái niệm phổ biến và một đường thực hành Universal Allocation khi hệ thống hỗ trợ. Không mặc định transaction code, app version hoặc khả năng receiver của mọi hệ thống giống nhau.

## 2. Cycle, segment và allocation run

| Khái niệm | Vai trò | Câu hỏi kiểm tra |
| --- | --- | --- |
| Cycle | Tập định nghĩa phân bổ có header và các segment | Phạm vi tổ chức, loại phân bổ, thời gian và chế độ nào? |
| Segment | Một bộ quy tắc nguồn, đích và cách chia | Chi phí nào chia cho receiver nào theo base nào? |
| Run | Một lần thực hiện định nghĩa với tham số | Kỳ/năm, ledger, dữ liệu, test hay live? |
| Run result | Dữ liệu và log của lần chạy | Sender/receiver thực tế nào được chọn, amount bao nhiêu? |
| Posting | Kết quả ghi nhận của run theo loại dữ liệu | Đã tạo journal entry actual hay chỉ mô phỏng/plan? |

SAP mô tả segment nhóm các sender dùng cùng quy tắc xác định giá trị và receiver dùng cùng quy tắc tracing factor; một cycle có thể có nhiều segment. Định nghĩa phải tách được các nhóm quy tắc khác nhau. [SAP Help — Allocation Segment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/b6995ca88c524372b0609345b693f8d5/6cbbd953189a424de10000000a174cb4.html)

Một cycle không phải một bút toán. Sửa cycle cũng không tự sửa kết quả đã ghi của lần chạy cũ.

### 2.1. Khi nào tách segment?

Nên tách khi cần quy tắc khác nhau, chẳng hạn:

- Cơ sở vật chất chia theo diện tích.
- CNTT chia theo số người dùng.
- Một nhóm account được phân bổ 100%, nhóm khác chỉ 90%.
- Receiver hoặc account phân bổ khác.
- Cách xác định base khác về loại dữ liệu hoặc kỳ tham chiếu.

Không tách quá nhiều segment chỉ vì muốn mỗi receiver có một tên riêng nếu cùng quy tắc đã mô tả đủ. Ngược lại, không gom hai cost pool có bản chất base khác nhau vào một segment rồi dùng một tỷ lệ tùy ý.

### 2.2. Header không thay chi tiết segment

Header đúng company code và kỳ không đảm bảo sender selection đúng account. Mỗi segment vẫn phải xác nhận:

```text
Sender selection:
Sender rule:
Sender share:
Receiver selection:
Receiver rule:
Receiver basis:
Weighting/scaling nếu có:
Allocation account/structure:
Phần giữ lại và ngoại lệ:
```

Một điều kiện rộng như “mọi account của trung tâm IT” có thể đưa vào khoản không được phép phân bổ hoặc credit từ lần chạy trước. Phải kiểm tra tập dòng nguồn mà run thực sự lấy.

## 3. Sender: chọn cost pool trước khi chọn tỷ lệ

### 3.1. Sender gồm đối tượng và dữ liệu giá trị

Không chỉ ghi “sender là IT”. Đặc tả cần nêu:

| Thành phần | Ví dụ |
| --- | --- |
| Loại đối tượng/ID | Cost center CC-IT |
| Phạm vi | Company code, controlling area, ledger |
| Account/cost element | Nhóm phí phần mềm và hỗ trợ được chọn |
| Loại dữ liệu | Actual hay plan |
| Kỳ nguồn | 06/2026 hoặc phạm vi tham chiếu được định nghĩa |
| Giá trị đủ điều kiện | Posted amount theo quy tắc được xác nhận |
| Dấu và credit | Cách xử lý credit memo/reversal có liên quan |
| Phần được phân bổ | Ví dụ 90% |
| Các dòng loại trừ | Account không thuộc pool, giao dịch riêng |
| Kết quả kỳ vọng | Amount được chọn và amount được chuyển |

“Posted amounts” không có nghĩa mọi dòng trên account đều được dùng bất kể kỳ, ledger hoặc điều kiện khác. Cần xem selection và kết quả sender của run.

### 3.2. Sender share khác receiver share

Ví dụ độc lập:

```text
Cost pool được chọn: 72 triệu
Sender share: 90%
Amount cần chia: 64,8 triệu
Giữ lại từ pool: 7,2 triệu
```

Sau đó receiver chia 64,8 triệu theo tỷ lệ riêng. Nếu receiver A có tỷ lệ 50%, A nhận:

```text
72 ×90% ×50% =32,4 triệu
```

Không lấy A nhận 50% của72 rồi cộng thêm 90%, cũng không dùng 90% như tỷ lệ riêng của mỗi receiver.

### 3.3. Loại trừ account khác giữ lại một tỷ lệ

Hai trường hợp khác nhau:

- Account sửa chữa 10 triệu không thuộc sender selection: không nằm trong pool.
- Pool IT72 triệu được chọn nhưng chỉ chuyển90%: 7,2 triệu ở lại do sender share.

Báo cáo sender net cần giải thích cả hai. Một số dư nguồn không bằng0 có thể đúng thiết kế, không phải lỗi cần ép hết.

### 3.4. Chồng lấn sender

Nếu hai segment cùng chọn một cost pool và đều chia toàn bộ, có nguy cơ chuyển cùng chi phí nhiều lần hoặc tạo kết quả ngoài dự kiến theo cơ chế xử lý. Không dựa vào hy vọng hệ thống tự loại trùng.

Lập ma trận phủ nguồn:

| Segment | Sender | Account group | Phần chuyển | Có giao nhau với segment khác? |
| --- | --- | --- | --- | --- |
| S-FAC | CC-FAC | RENT + ELEC | 100% | Không trong ca |
| S-IT | CC-IT | LIC + SUPPORT | 90% | Không trong ca |

Nếu có giao nhau, phải nêu mục đích, share và cách xử lý được hỗ trợ trước khi chạy. Không coi chia hai segment thành một phương pháp mặc định để tự chuyển 100% hai lần.

## 4. Receiver: tập đích phải rõ trước khi chuẩn hóa tỷ lệ

### 4.1. Receiver không chỉ là danh sách tên

Cần xác nhận:

- Loại đối tượng được allocation context hỗ trợ.
- ID, controlling area/company code và hiệu lực.
- Trạng thái cho phép nhận posting.
- Vai trò nhận phù hợp.
- Tập chọn là single, interval, group hay điều kiện.
- Có sender nằm trong tập receiver không.
- Có receiver ngoài phạm vi vô tình được group đưa vào không.

Một group đúng tên nhưng thêm thành viên sau đó có thể làm thay đổi mẫu số tracing factor và số tiền mọi receiver.

### 4.2. Receiver selection và receiver basis là hai việc

Receiver selection xác định ai có thể được xem xét. Receiver basis cung cấp dữ liệu để tính phần nhận của từng đối tượng.

Ví dụ:

```text
Selection: CC-A, CC-B, CC-C
Basis: diện tích hợp lệ trong kỳ của từng cost center
```

Một receiver thuộc selection nhưng thiếu base không tự đồng nghĩa nó có base 0 hoặc phải nhận một phần bằng nhau. Cần chính sách cho ngoại lệ và hành vi hệ thống được kiểm chứng.

### 4.3. Giới hạn một công ty trong ca

Ca CO07 dùng cùng company code để tập trung quy tắc phân bổ. Nếu đưa receiver ở công ty khác, cần phân tích intercompany, account và cấu hình liên quan. Không mở rộng selection bằng dấu sao để “chọn được hết” mà chưa xác định tác động.

Profit center, cost center, WBS và profitability segment có mục đích khác nhau. Không dùng tên đối tượng giống nhau như bằng chứng chúng có cùng khả năng nhận.

## 5. Tracing factor và receiver rule

### 5.1. Tracing factor là căn cứ chia

Tracing factor có thể dựa vào diện tích, số nhân viên, số người dùng, lượng giao dịch hoặc giá trị tham chiếu phù hợp với quy trình. Nó phải có quan hệ với cách tiêu thụ dịch vụ hoặc một chính sách phân bổ đã được chấp nhận.

SAP mô tả receiver rule như variable portions, fixed percentages, fixed portions và fixed amounts. Variable portions cần dữ liệu tham chiếu để xác định tỷ lệ. [SAP Help — Receiver Rule](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/51f37e43ceab4444b752111f7868a482.html?version=latest)

| Receiver rule | Dữ liệu cung cấp | Cách hiểu |
| --- | --- | --- |
| Variable portions | Base lấy từ dữ liệu tham chiếu | Tỷ lệ thay đổi khi base thay đổi |
| Fixed percentages | Tỷ lệ xác định sẵn | Ví dụ 50%/30%/20% của amount được chia |
| Fixed portions | Các phần tương đối | Ví dụ5:3:2, cần chuẩn hóa |
| Fixed amounts | Số tiền đích cụ thể | Cần đối chiếu tổng và phần dư theo thiết kế |

Không gọi số “5” trong fixed portions là 5% nếu không có dữ kiện đó. Các lựa chọn và trường khả dụng phụ thuộc allocation context/type của hệ thống.

### 5.2. Công thức chuẩn hóa cơ bản

Với base không âm và tổng dương:

```text
Effective base_i = Tracing factor_i ×Weight_i
Tỷ lệ_i =Effective base_i /Tổng effective base
Amount_i = Amount được chia ×Tỷ lệ_i
```

Nếu weight đều1, tỷ lệ chỉ dựa base gốc.

Công thức là mô hình kiểm tra tay của bài. Nếu hệ thống có scaling âm, rounding, reference period hoặc quy tắc khác, cần đưa chúng vào trước khi so kết quả.

### 5.3. Weighting factor khác base gốc

Giả sử số người dùng A 40, B 30, C 10; weight A 2, B1, C1:

```text
Base gốc:      40 /30 /10
Base hiệu lực: 80 /30 /10
Tổng:          120
```

Weight 2 không có nghĩa A được nhận thêm2 đồng hoặc thêm2% nguyên amount. Nó nhân vào base rồi cả tập được chuẩn hóa lại.

SAP mô tả receiver weighting factor nhân vào tracing factor theo quy trình tương ứng. Khi có weight khác1, phải ghi căn cứ và đọc đúng độ chính xác trường. [SAP Help — Defining Receiver Weighting Factors](https://help.sap.com/docs/SAP_ERP/49fc4b036bc14cceb9bcf1a45e472f20/5cbfd953189a424de10000000a174cb4.html)

### 5.4. Kỳ, unit và nguồn của base

Đặc tả base cần đủ:

```text
Tên/key figure:
Unit:
Actual hay plan:
Kỳ tham chiếu:
Ledger/currency nếu dùng amount:
Đối tượng được ghi:
Nguồn và người xác nhận:
Cách cập nhật:
Weight/scaling:
Phản ứng khi thiếu/0/âm:
```

Không cộng300 m² với40 người dùng trong cùng một mẫu số. Không dùng amount VND và USD như các số cùng đơn vị. Không lấy plan headcount nếu đặc tả yêu cầu actual mà không ghi rõ thay đổi.

### 5.5. Statistical key figure fixed và total

SAP phân biệt SKF fixed value có thể được mang tiếp sang các kỳ sau trong năm theo dữ liệu actual, trong khi total value chỉ có hiệu lực ở kỳ được ghi. Chọn đúng loại và kiểm tra giá trị kỳ đích. [SAP Help — Statistical Key Figure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/6186d253913e4608e10000000a174cb4.html)

Diện tích hoặc số người dùng tương đối ổn định có thể được quản trị theo loại phù hợp trong thiết kế; lượng giao dịch từng tháng có thể cần giá trị từng kỳ. Không mặc định “không nhập tháng này” luôn nghĩa là0 hoặc luôn lấy tháng trước.

Nếu dùng amount làm reference base, SAP có các trường về currency, actual/plan, plan category hoặc ledger theo context. Các giá trị này phải được ghi để tái hiện tỷ lệ. [SAP Help — Receiver Basis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/cb2b3307a05c4d669d04d2bf13c26b38-2823.html)

## 6. Chọn loại phân bổ trước khi đặt account

### 6.1. Distribution và overhead allocation/assessment

| Cách phân bổ | Tài khoản tại receiver | Hệ quả khi đọc |
| --- | --- | --- |
| Distribution theo cơ chế tương ứng | Giữ account/cost element gốc | Thấy các bản chất gốc tại receiver |
| Overhead allocation/assessment theo thiết kế | Dùng secondary allocation account hoặc cấu trúc | Cần truy sender để giải thích thành phần gốc |

SAP mô tả overhead allocation chuyển các cost element nguồn theo nhóm hoặc cộng dồn sang secondary cost element; sender/receiver vẫn được giữ trong dấu vết chứng từ. [SAP Help — Overhead Allocation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/ed7435b7d60d40799a62f8080f7c317b-661.html?locale=en-US&q=KKSS&state=PRODUCTION&version=2022.3_UPA)

Chọn type vì yêu cầu thông tin và luồng chi phí, không chỉ vì một app tạo cycle dễ hơn.

### 6.2. Không trộn hai phương pháp trong cùng phép tính

Ca chính dùng overhead allocation cho cả hai segment và hai allocation account khác nhau. Nhánh distribution ở cuối bài là độc lập.

Không chạy cả distribution và overhead allocation cho cùng90 triệu để so rồi giữ cả hai kết quả. Khi thực hành so phương pháp, đặt lại hoặc đảo đúng kết quả cũ theo cơ chế được hỗ trợ.

### 6.3. Allocation không phải payment

Bút toán nội bộ ghi Nợ receiver và Có sender không tự:

- Tạo supplier invoice.
- Thanh toán AP.
- Làm BANK giảm.
- Tạo doanh thu ngoài.

Phải đối chiếu theo net của luồng, không cộng debit nguồn và debit receiver rồi bỏ credit sender.

## 7. Tình huống chính CO07

### 7.1. Phạm vi và giả định

- Company code CO07, một controlling area phù hợp.
- Kỳ 06/2026, actual data, VND, một ledger phân tích được xác nhận.
- Dùng Universal Allocation/Overhead Allocation nếu sandbox hỗ trợ.
- Cycle học tập: CY-CO07.
- Hai segment độc lập: S-FAC và S-IT.
- Không iterative processing, không luồng qua lại giữa hai sender.
- Không cumulative processing; chỉ xét kỳ 06/2026.
- Không chi phí hoặc base đầu kỳ ngoài dữ kiện.
- Tất cả cost center hợp lệ và cho phép posting.
- Không thuế, tỷ giá, intercompany hoặc rounding ngoài ví dụ.
- Weight đều1; base đều được xác nhận dương.
- Các receiver chưa có chi phí riêng trong phạm vi ca, chỉ xét allocation nhận.
- Chưa có live run trước đó cho cùng dữ liệu/kỳ.
- Các mã là nhãn học tập, phải mapping sang ID thật.

### 7.2. Chi phí nguồn

Đơn vị: triệu VND.

| Sender | Account học tập | Amount | Được chọn phân bổ? |
| --- | --- | ---: | --- |
| CC-FAC | RENT, thuê địa điểm | 60 | Có, S-FAC |
| CC-FAC | ELEC, điện dùng chung | 30 | Có, S-FAC |
| CC-FAC | REPAIR-LOCAL, sửa chữa riêng | 10 | Không trong cycle này |
| CC-IT | LIC, bản quyền phần mềm | 48 | Có, S-IT |
| CC-IT | SUPPORT, hỗ trợ | 24 | Có, S-IT |
| Tổng nguồn | | 172 | |

Chi phí nguồn được giả định đã ghi đúng. Không lập lại invoice khi tạo cycle.

### 7.3. Receiver và base

| Receiver | Diện tích m² cho S-FAC | Số người dùng cho S-IT |
| --- | ---: | ---: |
| CC-A | 300 | 40 |
| CC-B | 200 | 30 |
| CC-C | 100 | 10 |
| Tổng | 600 | 80 |

Diện tích và người dùng là hai bộ base riêng. Cả hai có dữ liệu hợp lệ trong kỳ theo cách quản trị SKF đã được xác nhận.

### 7.4. Đặc tả segment

| Thuộc tính | S-FAC | S-IT |
| --- | --- | --- |
| Sender | CC-FAC | CC-IT |
| Account nguồn | RENT +ELEC | LIC +SUPPORT |
| Sender rule | Posted amounts của phạm vi đã chọn | Posted amounts của phạm vi đã chọn |
| Cost pool | 90 triệu | 72 triệu |
| Sender share | 100% | 90% |
| Amount cần chia | 90 triệu | 64,8 triệu |
| Receiver | CC-A/B/C | CC-A/B/C |
| Receiver rule | Variable portions | Variable portions |
| Base | Diện tích actual hợp lệ của kỳ | Người dùng actual hợp lệ của kỳ |
| Weight | 1/1/1 | 1/1/1 |
| Allocation account | ALLOC-FAC | ALLOC-IT |
| Phần ở nguồn | Account sửa chữa 10 triệu ngoài selection | 7,2 triệu do share 90% |

Đây là đặc tả nghiệp vụ. Tên tab/trường và value help cụ thể phải theo release đích. Không tự đặt numeric rule code khi chưa đọc công cụ.

### 7.5. Đề bài

1. Tính amount được chọn và amount được phân bổ của từng sender.
2. Tính tỷ lệ S-FAC và S-IT.
3. Tính số tiền mỗi receiver theo từng segment.
4. Tính sender net còn lại.
5. Đối chiếu tổng 172 triệu sau allocation.
6. Viết bút toán nội bộ tổng quát.
7. Lập các tiêu chí test run trước live run.
8. Giải thích vì sao sender không cần về0 trong ca này.
9. Nêu cách chứng minh không chạy cùng dữ liệu hai lần.
10. Tách kỳ vọng tính tay khỏi quan sát SAP.

## 8. Tự đối chiếu CO07

### 8.1. Segment S-FAC

```text
Cost pool =60 +30 =90 triệu
Sender share =100%
Amount chia =90 triệu

Tổng diện tích =300 +200 +100 =600 m²
```

| Receiver | Base m² | Tỷ lệ | Amount triệu VND |
| --- | ---: | ---: | ---: |
| CC-A | 300 | 50% | 45 |
| CC-B | 200 | 33,333…% | 30 |
| CC-C | 100 | 16,666…% | 15 |
| Tổng | 600 | 100% | 90 |

Dùng tỷ lệ đầy đủ khi tính, không cắt33,333…% thành33% rồi tạo thiếu tiền. Các amount 45/30/15 là số chia hết trong ca.

Bút toán nội bộ về mặt kinh tế:

```text
Nợ ALLOC-FAC / CC-A    45 triệu
Nợ ALLOC-FAC / CC-B    30 triệu
Nợ ALLOC-FAC / CC-C    15 triệu
    Có ALLOC-FAC / CC-FAC       90 triệu
```

CC-FAC có cost 100 triệu, credit 90, net 10 triệu. Account REPAIR-LOCAL 10 triệu không thuộc pool của cycle, nên số dư10 là đúng giả định.

### 8.2. Segment S-IT

```text
Cost pool =48 +24 =72 triệu
Sender share =90%
Amount chia =72 ×90% =64,8 triệu
Phần pool giữ lại =7,2 triệu

Tổng người dùng =40 +30 +10 =80
```

| Receiver | Base người dùng | Tỷ lệ | Amount triệu VND |
| --- | ---: | ---: | ---: |
| CC-A | 40 | 50% | 32,4 |
| CC-B | 30 | 37,5% | 24,3 |
| CC-C | 10 | 12,5% | 8,1 |
| Tổng | 80 | 100% | 64,8 |

Bút toán nội bộ:

```text
Nợ ALLOC-IT / CC-A     32,4 triệu
Nợ ALLOC-IT / CC-B     24,3 triệu
Nợ ALLOC-IT / CC-C      8,1 triệu
    Có ALLOC-IT / CC-IT          64,8 triệu
```

Không phân bổ72 triệu rồi lại giữ7,2 bằng một bút toán không có căn cứ. Thiết kế share 90% đã xác định amount cần chia ngay trong segment.

### 8.3. Tổng receiver

| Receiver | S-FAC | S-IT | Tổng triệu VND |
| --- | ---: | ---: | ---: |
| CC-A | 45 | 32,4 | 77,4 |
| CC-B | 30 | 24,3 | 54,3 |
| CC-C | 15 | 8,1 | 23,1 |
| Tổng | 90 | 64,8 | 154,8 |

Tổng allocation:

```text
90 +64,8 =154,8 triệu
```

Một tổng 154,8 đúng chưa chứng minh từng receiver đúng. Cần đối chiếu cả77,4/54,3/23,1 và từng base.

### 8.4. Tổng sender và cầu nối

| Đối tượng | Cost nguồn | Credit allocation | Net sau allocation |
| --- | ---: | ---: | ---: |
| CC-FAC | 100 | -90 | 10 |
| CC-IT | 72 | -64,8 | 7,2 |
| Tổng sender | 172 | -154,8 | 17,2 |

```text
Net sender 17,2
+ receiver 154,8
=172 triệu
```

Tổng chi phí trong phạm vi vẫn 172 triệu. Không cộng172 với154,8 thành 326,8 triệu để báo chi phí công ty.

### 8.5. Dữ liệu truy vết tại receiver

Receiver CC-A cần giải thích được:

```text
45 triệu từ S-FAC:
90 ×300/600

32,4 triệu từ S-IT:
72 ×90% ×40/80

Tổng 77,4 triệu
```

Chỉ ghi “CC-A nhận 50%” là thiếu: A có50% trong cả hai segment nhưng mẫu số và sender amount khác nhau. Hồ sơ cần giữ nguồn và base riêng của từng segment.

## 9. Thiết lập cycle trong công cụ SAP

### 9.1. Xác nhận phiên bản và khả năng

Ghi:

- Product/edition/release.
- App hoặc transaction dùng để tạo/sửa.
- Allocation context và type.
- Actual/plan, ledger và phạm vi công ty.
- Loại sender/receiver hỗ trợ.
- Quyền tạo, đổi, chạy và đảo.
- Cycle/version hoặc ngày hiệu lực.

Manage Allocations có các phiên bản theo release; SAP cũng có công cụ theo dõi định nghĩa cycle tại live run. Không lấy hướng dẫn một phiên bản app làm bằng chứng mọi phiên bản đều có cùng chức năng chỉnh sửa. [SAP Help — Universal Allocation, release 2025 FPS01](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/d0557910e88c4003bc3c028a3907d101.html)

Nếu chỉ có quyền xem, vẫn có thể lập đặc tả và kiểm tra định nghĩa hiện có. Không mô tả việc xem đó như đã tạo cycle.

### 9.2. Thứ tự nhập nghiệp vụ

1. Tạo/chọn header đúng context, type, phạm vi và hiệu lực.
2. Tạo S-FAC với account/source selection hẹp.
3. Nhập sender rule/share và account phân bổ.
4. Chọn receiver A/B/C.
5. Chọn receiver rule Variable Portions và base diện tích.
6. Đọc lại base, unit, kỳ và weight.
7. Tạo S-IT bằng quy tắc tương ứng cho người dùng và sender share 90%.
8. Kiểm tra không chồng account/source giữa hai segment.
9. Lưu định nghĩa và đọc lại toàn bộ giá trị có hiệu lực.
10. Chuẩn bị tham số run và kết quả dự kiến.

Đây là trình tự chức năng, không phải các nút màn hình cố định. Dùng field help của app/release để mapping đặc tả.

### 9.3. Kiểm tra nhóm và khoảng

Nếu dùng group thay single entries, xuất hoặc xem danh sách thành viên tại thời điểm chạy.

Đặc biệt kiểm tra:

- Group account có vô tình chứa REPAIR-LOCAL không.
- Group receiver có thêm CC-FAC hoặc CC-IT không.
- Interval có chọn các ID không mong muốn không.
- Receiver hiệu lực trong kỳ có bị bỏ vì master/date không.
- Group đã thay đổi sau test run chưa.

Định nghĩa cycle không đổi nhưng master/group/base đổi vẫn có thể làm live result khác test result.

## 10. Validate, test run, live run và reversal

### 10.1. Chọn đúng run type

Trong Universal Allocation được SAP mô tả:

- Validation kiểm tra định nghĩa/dữ liệu theo cơ chế, không thay mô phỏng posting.
- Test run mô phỏng và không tạo actual journal entry.
- Live run xử lý dữ liệu thật; actual và plan có kết quả lưu khác nhau.
- Reversal dùng để đảo kết quả live theo phạm vi được hỗ trợ.

Không coi journal entry mô phỏng trong màn hình kết quả test là đã ghi sổ. [SAP Help — Allocation Run Types](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/3810e9cec06e4ad79d395310894d43c2.html?q=costing+sheet)

Bài CO07 là actual data. Nếu sandbox chạy plan, không kết luận đã tác động actual expense.

### 10.2. Test run cần xem gì?

Không chỉ nhìn thông báo “success”. Đọc:

| Nhóm | Đối chiếu CO07 |
| --- | --- |
| Run parameters | Kỳ 06/2026, đúng cycle, actual, ledger/currency |
| Sender S-FAC | Selected pool 90, amount allocated90 |
| Sender S-IT | Selected pool 72, allocated64,8 |
| Receiver S-FAC | Base300/200/100, amount 45/30/15 |
| Receiver S-IT | Base40/30/10, amount 32,4/24,3/8,1 |
| Retained | FAC 10; IT 7,2 theo thiết kế |
| Account | ALLOC-FAC và ALLOC-IT đúng |
| Messages | Lỗi/cảnh báo/skip có được giải thích không |
| Posting status | Test không tạo actual journal entry |

SAP Run Allocations hỗ trợ test, xem chi tiết sender/receiver, log và reverse completed live run trong nhánh được mô tả. [SAP Help — Run Allocations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e217cc30a2994a2981cdf2234faded9b.html)

### 10.3. Đọc dữ liệu base thực tế trong result

Khi có Variable Portions, dùng các trường tracing factor, weighting factor, portion type/set và tỷ lệ nếu công cụ cung cấp. Điều tra phải cho biết hệ thống thật sự đọc300/200/100 hay một bộ dữ liệu khác.

SAP Run Results cho phép xem sender/receiver và các trường base liên quan, đồng thời phân biệt journal entries live với theoretical journal entries test. [SAP Help — Run Results](https://help.sap.com/docs/PRODUCT_ID/1cbcff7ccd35405ab445b223c1ab1588/cf45d0cf4ca04d46ae1bcf48ad072b77.html?locale=en-US&state=PRODUCTION&version=latest)

Nếu cột chưa hiển thị, kiểm tra layout/details theo quyền. Không tự điền giá trị tính tay vào ô “base quan sát”.

### 10.4. Trước live run

Chỉ chạy trong sandbox được giao khi:

- Kỳ và phạm vi đúng.
- Dữ liệu cost/base đã được chốt cho ca.
- Test result được giải thích.
- Không có live run cũ chưa đảo cùng phạm vi.
- Định nghĩa/group/base không đổi ngoài dự kiến sau test.
- Có người chịu trách nhiệm và lưu bằng chứng.

Không mở rộng receiver hoặc account trong live run để thử thêm mà vẫn dùng đáp án CO07.

### 10.5. Chạy lại sau thay đổi

Với Universal Allocation trong tài liệu được dẫn, live run cùng fiscal period/data set có điều kiện reversal trước một live run mới. Nếu dùng cơ chế cổ điển hoặc processing mode khác, đọc quy tắc đúng công cụ; không tự suy mọi rerun là incremental hoặc luôn an toàn. [SAP Help — Allocation Run Types, live và reversal](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/3810e9cec06e4ad79d395310894d43c2.html?q=costing+sheet)

Quy trình kiểm soát:

```text
Xác định run đã ghi
→ giữ bằng chứng kết quả cũ
→ xác định phạm vi cần đảo và phụ thuộc phía sau
→ reverse theo chức năng hỗ trợ
→ kiểm tra tác động đã được đảo
→ sửa dữ liệu/định nghĩa
→ test lại
→ live một kết quả hiện hành
→ đối chiếu net và lịch sử
```

Không xóa cycle cũ rồi tạo tên mới để tránh kiểm tra lịch sử. Không giả định đổi tên run làm cùng chi phí trở thành một pool mới.

## 11. Nhánh thay đổi và kết quả đối chứng

Các nhánh sau độc lập. Đặt lại về CO07 trước mỗi lần thử; nếu đã có live run, xử lý kết quả cũ theo đúng chức năng trước thử lại.

### 11.1. Nhánh A: thay base CNTT

Giả sử người dùng A tăng từ40 lên 50, B 30 và C 10 giữ nguyên. Amount S-IT vẫn64,8 triệu:

```text
Tổng mới =50 +30 +10 =90
```

| Receiver | Base mới | Amount mới triệu VND |
| --- | ---: | ---: |
| CC-A | 50 | 36 |
| CC-B | 30 | 21,6 |
| CC-C | 10 | 7,2 |
| Tổng | 90 | 64,8 |

So với nhánh gốc32,4/24,3/8,1, tổng không đổi nhưng số nhận thay đổi.

Đừng sửa fixed percentages sang50/30/10 rồi coi đúng với base mới. Đó là các phần tương đối, không phải các phần trăm tổng 90 được dùng trực tiếp.

### 11.2. Nhánh B: weight A bằng2

Giữ base gốc40/30/10, đổi weight A 2:

```text
Effective base =80/30/10
Tổng =120
```

| Receiver | Effective base | Amount triệu VND |
| --- | ---: | ---: |
| CC-A | 80 | 43,2 |
| CC-B | 30 | 16,2 |
| CC-C | 10 | 5,4 |
| Tổng | 120 | 64,8 |

Weight phải có căn cứ. Không nhập2 chỉ vì người dùng muốn CC-A nhận nhiều hơn mà không có đặc tả.

### 11.3. Nhánh C: base C bằng0 có căn cứ

Giữ diện tích A 300/B 200, C được xác nhận không sử dụng diện tích trong kỳ và base 0. Không phải “không có dữ liệu”.

```text
S-FAC90 triệu
Tổng area =500
A =90 ×300/500 =54
B =90 ×200/500 =36
C =0
```

Đây là kỳ vọng toán học nếu rule/context xử lý zero như thiết kế và receiver vẫn được kiểm soát. Phải đọc hành vi và log thật.

Nếu C chỉ thiếu dữ liệu, không tự gán0 rồi phân bổ lại toàn bộ cho A/B. Cần xác minh trước vì việc đó thay chi phí của mọi receiver.

### 11.4. Nhánh D: tất cả base bằng0

Mẫu số bằng0 nên công thức tỷ lệ không xác định. Chính sách của ca là giữ ngoại lệ để hoàn thiện base trước khi live, không chia đều hoặc gán receiver tùy ý.

Hệ thống có thể lỗi, bỏ qua hoặc có quy tắc khác tùy cấu hình. Ghi hành vi thật; không tự mô tả mọi SAP đều có cùng fallback. Nếu doanh nghiệp chọn fallback, phải có đặc tả và kiểm thử riêng.

### 11.5. Nhánh E: sender share IT thành100%

Cost pool 72 triệu, base gốc40/30/10:

```text
A =36
B =27
C =9
Tổng =72
Sender IT net =0
```

So với thiết kế90%, các receiver nhận thêm3,6/2,7/0,9 triệu; tổng thêm7,2. Thay đổi này không phải lỗi nếu đã được chấp thuận, nhưng không được âm thầm thay chỉ để nguồn về0.

## 12. Tách distribution làm đối chứng

Chỉ thử riêng segment cơ sở vật chất, cùng pool 90 triệu và base300/200/100. Dùng distribution được hỗ trợ thay overhead allocation, không giữ cả hai kết quả.

Kỳ vọng account detail:

| Account nguồn | CC-A | CC-B | CC-C | Tổng triệu VND |
| --- | ---: | ---: | ---: | ---: |
| RENT 60 | 30 | 20 | 10 | 60 |
| ELEC 30 | 15 | 10 | 5 | 30 |
| Tổng | 45 | 30 | 15 | 90 |

Tổng receiver vẫn45/30/15 nhưng chi tiết account khác với ALLOC-FAC của overhead allocation.

Kết quả này cho thấy: cùng sender amount và tracing factor chưa đủ xác định account tại receiver. Allocation type và account/structure mới quyết định cách biểu diễn luồng giá trị.

Không tuyên bố tài khoản gốc đã bị mất khỏi toàn hệ thống khi receiver chỉ thấy ALLOC-FAC. Cần lần về sender và source documents để giải thích thành phần.

## 13. Phụ thuộc, thứ tự và iteration

### 13.1. Không mặc định thứ tự tên segment là một dây chuyền

Trong CO07, S-FAC và S-IT độc lập. Nếu IT nhận chi phí cơ sở vật chất rồi muốn chuyển tiếp phần nhận đó, cần một đặc tả phụ thuộc khác.

Phải xác nhận:

- Cơ chế có đọc allocation của bước trước không.
- Source account selection có bao gồm secondary account nhận không.
- Giá trị sender được lấy ở thời điểm nào.
- Segment/cycle có xử lý sequential hoặc iterative theo thiết kế không.
- Phạm vi reversal và rerun khi bước trước thay đổi.

Không chỉ đổi tên S01/S02 rồi coi đã bảo đảm thứ tự kinh tế.

### 13.2. Cycle group và thứ tự chạy

SAP Run Allocations có thể dùng nhóm cycle và xác định thứ tự cho các cycle phụ thuộc trong chức năng tương ứng. Dùng công cụ và run result để xác nhận luồng, không suy từ vị trí hiển thị trên danh sách. [SAP Help — Run Allocations, cycle groups](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e217cc30a2994a2981cdf2234faded9b.html)

Nếu hai bước có phụ thuộc, không chạy song song chỉ vì công cụ cho chọn nhiều cycle. Nếu không có phụ thuộc, có thể tối ưu theo khả năng hệ thống nhưng vẫn giữ đối chiếu từng kết quả.

### 13.3. Luồng vòng tròn

Nếu FAC nhận chi phí từ IT và IT nhận ngược từ FAC, cần xem có mô hình iterative được hỗ trợ và có điều kiện hội tụ không. Không chạy qua lại nhiều lần bằng tay để “gần bằng0” mà không có cơ chế.

CO07 loại vòng tròn khỏi ca chính. Một kết quả đúng của ca độc lập không chứng minh mô hình reciprocal đã đúng.

### 13.4. Periodic khác cumulative

Ví dụ độc lập, cùng một sender:

```text
Kỳ 5: cost 100, tỷ lệ 50%/50%, đã phân bổ50/50
Kỳ 6: cost 100, tỷ lệ 25%/75%
```

Periodic đơn giản của kỳ 6:

```text
25 /75
```

Nếu mô hình cumulative được thiết kế để phân bổ tổng cost 200 theo tỷ lệ 25%/75% hiện tại và trừ kết quả cũ:

```text
Mục tiêu lũy kế:50 /150
Đã có kỳ 5:     50 /50
Điều chỉnh kỳ 6: 0 /100
```

Đây là ví dụ toán học theo giả định, không phải cam kết mọi cycle tự có cùng thuật toán. Cần ghi processing mode và tài liệu đúng release trước khi so kết quả.

## 14. Ngoại lệ và cách khoanh vùng

| Triệu chứng | Kiểm tra trước | Tránh xử lý sai |
| --- | --- | --- |
| Không chọn được sender | Kỳ, account group, actual/plan, ledger, validity | Không mở rộng mọi account cho qua |
| Amount thấp hơn pool | Sender share, credit/reversal, filter, dữ liệu muộn | Không tự post phần thiếu |
| Receiver không nhận | Selection, base, validity/lock, scope | Không coi thiếu base là0 |
| Tổng đúng nhưng từng đích sai | Tracing factor, weight, kỳ tham chiếu | Không chỉ ký tổng tiền |
| Base đã nhập nhưng không đọc | Loại SKF, period, actual/plan, portion set | Không nhập lặp mà chưa biết cơ chế cập nhật |
| Sender còn dư | Exclusion, share, lỗi/skip, rounding | Không ép nguồn0 bằng receiver tùy ý |
| Receiver nhận quá cao | Group tăng, thiếu receiver khác, weight/scaling | Không chỉ sửa amount đầu ra |
| Chạy lại có lỗi | Run cũ, data set/period, reversal requirement | Không đổi tên cycle để lách |
| Run finished có warning | Segment lỗi/skip, base hoặc account thiếu | Không xem finished là đủ |
| Report tổng cao | Bỏ credit sender, cộng test/live, chạy trùng | Không tạo journal bù không nguồn |

### 14.1. Negative tracing factor

Nếu base lấy từ amount, credit có thể làm một số receiver âm. Khi đó tỷ lệ không còn đơn giản là “mọi receiver nhận một số dương”.

SAP có các lựa chọn scaling negative factor theo segment trong phạm vi được mô tả. Chọn scaling là quyết định thay đổi kết quả phân bổ; không tự lấy absolute value để mọi số đẹp hơn. [SAP Help — Scaling Negative Factors](https://help.sap.com/docs/SAP_S4HANA_CLOUD/1cbcff7ccd35405ab445b223c1ab1588/c524a51f02ea43999240c55a68519c20.html)

CO07 dùng base dương. Nếu gặp số âm trong sandbox, ghi nguyên nhân và thiết kế xử lý trước khi tiếp tục so đáp án.

### 14.2. Sai dữ liệu gốc khác sai quy tắc

Nếu số người dùng C đúng là10 nhưng hệ thống đọc100, sửa dữ liệu/mapping hoặc bộ chọn. Nếu dữ liệu đúng nhưng quyết định weight sai, sửa định nghĩa và quy trình duyệt.

Không sửa amount receiver bằng tay để tránh sửa base sai; lần chạy sau có thể tái tạo cùng sai lệch.

### 14.3. Làm tròn

Khi phép chia không cho amount nguyên theo đơn vị tiền, đọc cách hệ thống phân bổ chênh rounding. Cần đối chiếu:

- Tổng phân bổ bằng tổng amount được chuyển trong phạm vi.
- Chênh rounding được giải thích.
- Tỷ lệ không bị cắt tùy ý.
- Cùng cơ sở đồng tiền và ledger.

Không nhân mọi tỷ lệ đã hiển thị làm tròn rồi kết luận hệ thống sai vài đồng.

### 14.4. Dữ liệu thay đổi sau test

Một invoice muộn có thể đổi sender amount; số người dùng mới có thể đổi base; group mới có thể thêm receiver. Vì vậy, giữ thời điểm và phiên bản dữ liệu để giải thích live result khác test.

Nếu run đúng dữ liệu mới, chưa chắc đó là lỗi hệ thống. Nhưng nếu ca thử yêu cầu đóng băng dữ liệu cũ, cần kiểm soát thay đổi trước live.

## 15. Quản trị định nghĩa và bằng chứng chạy

SAP Manage Allocation Changes có thể giữ định nghĩa cycle gắn với live run và so khác biệt giữa các định nghĩa được ghi nhận. Nếu chức năng có trong release đích, dùng nó để biết run cũ đã chạy với quy tắc nào. [SAP Help — Manage Allocation Changes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e697c9dd52324068a7eed7400760564b-2884.html?version=LATEST)

Tuy nhiên, định nghĩa cycle chưa bao gồm toàn bộ lịch sử dữ liệu base/source. Cần giữ thêm số liệu và thời điểm của cost pool, group và SKF đã dùng.

Mẫu hồ sơ:

```text
Mã ca:
Product/edition/release:
Company/controlling area:
Allocation context/type:
Actual/plan:
Ledger/currency:
Period/year:
Cycle và hiệu lực/definition version:

Segment:
Sender IDs/group:
Source accounts/group:
Sender rule/share:
Selected pool:
Allocated amount:
Excluded/retained amount:

Receiver IDs/group:
Receiver rule:
Portion type/set:
Base key figure/unit:
Reference period/ledger/category:
Base từng receiver:
Weight/scaling:
Tỷ lệ và amount dự kiến:

Run:
ID/name:
Validation/test/live/reversal:
Thời điểm:
Parameters:
Source/base snapshot:
Messages:
Sender/receiver result:
Journal entry hoặc simulated result:
Run cũ/reversal liên quan:

Đối chiếu:
Sender credit:
Receiver debit:
Sender remaining:
Net toàn phạm vi:
Kỳ vọng:
Quan sát:
Chênh lệch:
Phần chưa xác minh:
```

Không dùng screenshot tổng 154,8 triệu làm toàn bộ hồ sơ. Người xem cần tái hiện vì sao A 77,4, B 54,3 và C 23,1.

## 16. Bài tập tự kiểm tra

Các ca độc lập, không cộng vào CO07.

### 16.1. Đề bài

**Ca A — amount và share.** Cost pool 80 triệu, sender share 75%, receiver fixed portions2:1:1. Tính amount chuyển, từng receiver và phần còn lại.

**Ca B — thiếu receiver.** Pool 90 triệu chia theo area300/200/100. Receiver C bị bỏ khỏi selection nhưng base nguồn vẫn có100. Hãy tính kết quả nếu công cụ chuẩn hóa chỉ A/B và nêu rủi ro.

**Ca C — thiếu base.** C thuộc selection nhưng không có dữ liệu area. Có được thay bằng0 để chạy không? Cần xác minh gì?

**Ca D — chồng nguồn.** Hai segment đều chọn RENT 60 triệu của CC-FAC và đều share 100%. Cần làm rõ gì trước live? Vì sao tổng pool của mỗi segment đúng vẫn chưa đủ?

**Ca E — fixed percentage.** Receiver percentages50%,30%,10%, tổng 90%. Người thiết kế nói sẽ tự chia hết. Cần hỏi và kiểm tra điều gì?

**Ca F — test/live.** Allocation Results hiển thị journal entries của test run tổng 100 triệu. Có được kết luận G/L actual đã thay đổi không?

**Ca G — cycle đổi sau chạy.** Live run đã dùng base40/30/10. Sau đó sửa base50/30/10 và muốn live lại cùng kỳ. Cần làm gì để giữ một kết quả hiện hành và lịch sử đầy đủ?

**Ca H — tổng đúng, đích sai.** Receiver tổng 154,8 triệu đúng, nhưng A 84,6/B 49,5/C 20,7. Có đạt CO07 không? Nêu hướng điều tra.

### 16.2. Tự đối chiếu

**Ca A.**

```text
Amount chuyển =80 ×75% =60
Tổng portions =4
Receivers =30 /15 /15 triệu
Phần giữ lại =20 triệu
```

Không lấy 2:1:1 thành 2%/1%/1%.

**Ca B.** Nếu chuẩn hóa trên A/B, A 54 và B 36, C 0. Tổng90 vẫn đúng nhưng trách nhiệm sai so thiết kế có C. Kiểm tra group/selection và tính đầy đủ của receiver.

**Ca C.** Chưa được tự thay. Phân biệt dữ liệu thiếu với sử dụng thực bằng0. Kiểm tra unit, loại SKF, kỳ, actual/plan, đối tượng và thời điểm cập nhật. Chỉ chọn fallback theo chính sách đã được đặc tả và thử.

**Ca D.** Xác định mục đích giao nhau, cơ chế đọc dữ liệu và share của toàn bộ luồng; nguy cơ phân bổ lặp cùng RENT. Không tự dựa vào việc mỗi segment chọn được 60 để coi an toàn. Thu hẹp hoặc chia pool/share theo thiết kế trước chạy.

**Ca E.** Fixed percentages khác fixed portions. Cần xác định phần 10% còn lại được giữ, báo lỗi hay xử lý theo rule/context ra sao; không tự giả định hệ thống chuẩn hóa 90 thành100. Thử và ghi log/kết quả đúng giải pháp.

**Ca F.** Không. Trong test, journal entries có thể là mô phỏng. Kiểm tra run type và chứng từ actual được ghi thật, không chỉ tab tên Journal Entries.

**Ca G.** Đọc quy tắc rerun của công cụ, giữ bằng chứng run cũ, kiểm tra phụ thuộc, reverse đúng phạm vi nếu yêu cầu, sửa base rồi test/live theo cơ chế được hỗ trợ. Không đổi tên để tạo thêm một kết quả không được bù.

**Ca H.** Chưa đạt. Tổng đúng chỉ là điều kiện cần. Xem base/weight từng segment, account/source, receiver group, kỳ và definition version. So từng amount với45/30/15 và32,4/24,3/8,1 để khoanh segment sai.

## 17. Tiêu chí hoàn thành

Một thiết lập đạt yêu cầu khi có bằng chứng:

- Cycle/header đúng context, type, kỳ, dữ liệu và phạm vi.
- Từng segment có source pool và receiver rule rõ.
- Sender selection không đưa vào khoản bị loại hoặc chồng lấn ngoài chủ đích.
- Sender share và phần giữ lại được giải thích riêng.
- Base đúng đối tượng, unit, kỳ, loại dữ liệu và weight.
- Mọi receiver có amount truy được về công thức và dữ liệu nguồn.
- Test không bị nhầm live; live/reversal/rerun giữ đúng lịch sử và net.
- Sender credit bằng receiver debit trong cùng scope.
- Không cộng phân bổ nội bộ thành chi phí ngoài mới.
- Sai lệch được khoanh đúng lớp dữ liệu hoặc định nghĩa trước khi sửa.

Với CO07, kỳ vọng là phân bổ 154,8 triệu: A 77,4, B 54,3, C 23,1; sender giữ 17,2 triệu có căn cứ và tổng net toàn phạm vi vẫn 172 triệu. Chỉ gọi là đã kiểm chứng trên SAP sau khi đối chiếu các con số đó với run result, base, journal entry và thời điểm thực tế.
