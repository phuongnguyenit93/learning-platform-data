# Đối chiếu số bản ghi trước và sau transformation

> **Trọng tâm bài học:** Đối chiếu số bản ghi bằng grain, disposition, multiplicity và đường nguồn gốc tại từng biên của Transformation. **Nguyên tắc cốt lõi:** Mỗi thay đổi số dòng phải có hợp đồng và expected độc lập; tổng tiền, distinct count hoặc màu request không thay thế bằng chứng đủ cha, đủ leg và đúng payload.

## Mục tiêu học tập

- Phân biệt raw occurrence, selected, accepted, rejected, target leg, parent K và report cell bằng đơn vị đếm cụ thể.
- Tính chuỗi kiểm soát 16→13→11→15→8 và giải thích thay đổi có chủ đích thay vì mặc định lỗi mất dòng.
- Kiểm chứng multiplicity 1→1/1→2, tập khóa T và conservation theo từng cha, kể cả số âm và zero.
- Hợp nhất count/sum của package bằng group tuple, không cộng nhầm số nhóm cục bộ thành số nhóm toàn cục.
- Phát hiện lỗi bù trừ, thay khóa, mất/trùng zero và default sai dù chỉ số tổng hợp vẫn có thể khớp.
- Bàn giao hồ sơ PASS cho logic/tập accepted, HOLD cho toàn phạm vi còn reject và nêu rõ SAP runtime chưa kiểm.

## 1. Số dòng thay đổi cần có lời giải thích theo grain

Một nhóm dữ liệu nhận 16 dòng nguồn, monitor có 13 dòng qua lựa chọn, bước biến đổi tạo 15 dòng đích và báo cáo chỉ có 8 ô. Không thể kết luận luồng mất dữ liệu vì `16 ≠ 15`, cũng không thể kết luận luồng đúng vì tổng tiền khớp. Mỗi số đang đếm một đối tượng khác nhau. Điều phải chứng minh là mọi dòng nguồn đã có một kết cục được giải trình, mọi dòng đích có nguồn gốc đúng, và việc đổi grain diễn ra đúng hợp đồng.

Bài thuộc chương **Biến đổi và DTP** của module **SAP Data Analytics**. Trọng tâm là đối chiếu số bản ghi qua các biên lựa chọn, Transformation, ứng viên ghi đích và tổng hợp báo cáo. Khóa, payload, số tiền và tập dòng lỗi được dùng để làm rõ ý nghĩa của các số đếm, thay vì dạy lại cách tạo kết nối hoặc toàn bộ quy trình mô hình hóa BW/4HANA.

Đầu ra là một **hồ sơ đối soát theo biên**. Hồ sơ ghi được một dòng đang đại diện cho điều gì, tập dữ liệu nào được đếm, vì sao số dòng được phép đổi, phép kiểm nào phát hiện một thay đổi sai, và chỗ nào vẫn phải giữ kết luận chưa đủ bằng chứng. Một bảng chỉ có “before count”, “after count” và “difference” chưa phải hồ sơ này.

**Ranh giới thực hành:** toàn bộ chứng từ, ID, cost center, package và kết quả trong bài là tổng hợp. Mã JavaScript chỉ làm việc với mảng/object trong bộ nhớ. Không có kết nối, truy vấn, thực thi DTP, nạp, activation, sửa Transformation, sửa quyền, cấu hình, rollback hoặc phát hành SAP. Kết quả PASS của fixture không xác nhận một implementation SAP đã được chạy, cũng không tự cho phép thực hiện các thao tác đó.

SAP mô tả Transformation bằng các quy tắc tạo giá trị đích từ nguồn, còn DTP định nghĩa việc truyền dữ liệu, bao gồm lựa chọn tập cần chuyển. Vì vậy hai biên cần có kiểm soát riêng: nguồn bị lọc đúng chưa chứng minh giá trị biến đổi đúng; giá trị đúng chưa chứng minh lựa chọn đủ phạm vi. [SAP Learning: Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941)

## 2. Lập từ điển số đếm trước khi tính chênh lệch

### 2.1. Mỗi con số phải có nhãn đối tượng

| Nhãn kiểm soát | Đang đếm gì? | Ví dụ COUNT-009 | Điều không được suy ra |
|---|---|---|---|
| Raw rows | Dòng trong artifact đầu vào đã cấp | 16 ID duy nhất | Toàn bộ hệ thống nguồn thật đã được trích đầy đủ |
| Selected rows | Dòng thuộc lựa chọn đã công bố | 13 dòng | Cả 13 đều hợp lệ để tạo đích |
| Accepted source rows | Dòng vượt các cổng dữ liệu của lab | 11 dòng | Số dòng đích phải là 11 |
| Rejected source rows | Dòng trong scope nhưng chưa thể xử lý | 2 dòng | Dòng đã được sửa hoặc không còn cần quan tâm |
| Emitted legs | Dòng sau quy tắc phân bổ | 15 dòng | Có 15 giao dịch nguồn độc lập |
| Distinct target keys | Danh tính đích theo grain K+leg | 15 khóa | Payload của từng khóa đều đúng |
| Reporting cells | Nhóm ở phép tổng hợp đã chọn | 8 nhóm | Nguồn chỉ có 8 dòng chứng từ |
| Local package cells | Nhóm trong từng package trước gộp toàn cục | 7 và 4 | Có 11 nhóm toàn tập |

Không gọi mọi nhãn là “records loaded”. Trong một biên kiểm chứng thật được cho phép riêng, cần ghi đúng thuật ngữ hiển thị, object, request/run, processing step và bộ lọc đang xem. Cùng tên cột ở hai màn hình không tự bảo đảm cùng ý nghĩa hoặc cùng thời điểm.

SAP nêu monitor DTP có thông tin request, trạng thái và thông điệp ở các bước; trong ví dụ khóa học cũng có số bản ghi và runtime. Điều đó giúp chọn artifact để đối chiếu, nhưng không biến mọi chỉ số monitor thành số dòng current hay số ô Query. Bài này không gán các số tổng hợp bên dưới cho một cột monitor SAP cụ thể. [SAP Learning: Executing Data Transfer Processes and Exploring Master Data](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/executing-data-transfer-processes-and-exploring-master-data_d1833001-845f-4674-b94d-963b91ed62d0)

### 2.2. Grain là hợp đồng chứ không phải kết quả COUNT

Grain nguồn của COUNT-009 là **một dòng chứng từ hiện trạng trong một namespace xác định**. Khóa K có thứ tự:

`[source, client, company, fiscalYear, document, item, ledger]`

Grain sau Transformation là **một phần phân bổ của chính dòng nguồn đó**. Khóa T:

`[...K, leg]`

`leg` là `A`, `B` hoặc `D` theo quy tắc lab. Một dòng DIRECT chỉ có leg D; một dòng SPLIT có hai leg A/B. `costCenter` thuộc payload được tạo theo chính sách, không được dùng thay leg để che việc thiếu một phần phân bổ. `rid` là tên thuận tiện của dòng fixture, không phải business key trong một thiết kế SAP.

Grain báo cáo ở cuối là `[source, client, company, currency, costCenter]`. Nó không còn chứa document/item. Tổng hợp hợp lệ làm mất chi tiết trong **view tổng hợp**, không cho phép bỏ chi tiết khỏi artifact đối soát. Muốn giải trình từ một ô báo cáo cần danh sách các T đóng góp, hoặc đường nối tương đương được phép giữ.

### 2.3. Count, distinct count và multiplicity phải cùng tồn tại

- `COUNT(*)` đếm occurrence. Nó phát hiện candidate có 16 dòng thay vì 15 nhưng không chỉ rõ dòng nào lặp.
- `COUNT(DISTINCT T)` đếm khóa. Nó có thể vẫn là 15 khi một T bị lặp một occurrence, nên cần cả occurrence count.
- `COUNT(DISTINCT K)` sau phân bổ vẫn phải là 11. Nếu còn 10, có ít nhất một cha mất hoặc K đã đổi, dù T count có thể vẫn 15.
- Multiplicity theo K là số leg của từng cha. DIRECT cần 1, SPLIT cần 2, đúng cả danh tính leg và payload, không chỉ đúng số lượng.
- `COUNT(DISTINCT document)` không phải số chứng từ nghiệp vụ đầy đủ khi document có thể lặp giữa company, source, client, year hoặc ledger.

Không nối K bằng một dấu phân cách tùy ý rồi coi là không thể va chạm. Oracle dùng serialization của array các primitive string đã kiểm miền. Đây là lựa chọn lab để biểu diễn tuple, không phải định dạng semantic key vật lý của BW.

## 3. Những thay đổi số dòng nào được phép?

### 3.1. Lọc đúng phạm vi: 1→0 có lý do

COUNT-009 chọn company `1000` hoặc `2000` và period `202612`. R12–R14 ngoài scope và không được chuyển sang validator chuyên môn. Bộ lọc có thứ tự lý do: company trước, period sau. R14 vi phạm cả hai nhưng chỉ được ghi một kết cục `FILTER_COMPANY`; không cộng R14 vào hai loại lỗi để làm phương trình phân hoạch sai.

`FILTERED` khác `REJECTED`. Dòng ngoài phạm vi của yêu cầu v1 không phải dòng lỗi nghiệp vụ cần lấp default. Dòng trong phạm vi nhưng có currency không hỗ trợ vẫn là phần chưa xử lý của yêu cầu, không được đổi nhãn thành filtered chỉ để loại khỏi denominator.

### 3.2. Phân bổ có chủ đích: 1→2 không phải duplicate

Tài liệu SAP về rule groups minh họa nhiều bộ quy tắc tạo giá trị cho các vai trò đích khác nhau. Đó là một lý do không thể mặc định mọi Transformation là một phép 1:1. Tổ hợp rule thực tế vẫn phải được kiểm theo release/runtime và thiết kế đích. [SAP Learning: Using Rule Groups](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-rule-groups_bf446d65-f7fc-4e4a-b2f1-060918a9ce82)

Quy tắc hai leg trong bài là **hợp đồng phân bổ tổng hợp riêng**, không phải tuyên bố SAP tự tạo đúng tỷ lệ này khi bật thêm rule group. Không phải mọi fan-out đều bảo toàn tiền: hai vai trò khác chỉ tiêu có thể không được cộng chung. Ở COUNT-009, cả hai leg cùng chỉ tiêu phân bổ và hợp đồng yêu cầu tổng leg bằng signed amount nguồn.

| policy | Leg bắt buộc | Cost center | Cách tính amountMinor |
|---|---|---|---|
| DIRECT_A | D | CC_A | Giữ nguyên amount nguồn |
| DIRECT_B | D | CC_B | Giữ nguyên amount nguồn |
| SPLIT | A và B | CC_A và CC_B | A = trunc-toward-zero(amount×3/5); B = amount−A |

Với R10=-10001 VND, A=-6000 và B=-4001. Phần dư được giữ ở B, nên tổng vẫn -10001. Không dùng `Math.floor` cho âm rồi cho rằng đó là cùng chính sách; floor sẽ tạo -6001/+phần dư khác. Không quy đổi VND sang USD hoặc cộng tiền khác currency.

### 3.3. Routine và aggregation là các biên phải chứng minh riêng

SAP mô tả start routine xử lý từng package theo cấu trúc nguồn và end routine theo cấu trúc đích; routine có thể làm thay đổi tập dòng. Do đó khi thiết kế có routine, hồ sơ phải chỉ ra count trước/sau routine và lý do của các dòng bị loại hoặc tạo thêm. Bài chỉ đọc khái niệm, không cung cấp mã routine để triển khai. [SAP Learning: Using Start Routine, End Routine and Expert Routine](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-start-routine-end-routine-and-expert-routine_b1998c3c-296e-4ac6-9276-0ea1046bad7e)

Cũng không coi count ở ứng viên sau Transformation là count active của mọi loại aDSO. Mô hình đích, semantic key, aggregation và trạng thái khả dụng có thể làm số đếm khác. Khóa học SAP có ví dụ Standard aDSO cần activation và dùng source system trong khóa để giữ namespace. Điều này hỗ trợ yêu cầu ghi cấu hình, không cho phép giả định mọi đích đều có cùng hành vi. [SAP Learning: Loading Data into the Data Warehouse Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-data-warehouse-layer_cf76d13e-4858-4d7e-a47f-500a69e96b86)

Ở bài này không có persistence hoặc activation thật. “Target candidate” là tập object sau biến đổi, vẫn có 15 T; “report cells” là một phép nhóm khác trên cùng candidate. Không gọi hai artifact đó là ảnh chụp bảng vật lý SAP hoặc kết quả một request đã chạy.

## 4. Hồ sơ kiểm soát theo từng biên

### 4.1. Các điều kiện phải đóng băng

| Thành phần | Giá trị của COUNT-009-v1 | Lý do phải ghi |
|---|---|---|
| Scope | company1000/2000, period202612; namespace giữ đầy đủ | Tránh so hai tập có bộ lọc khác nhau |
| Input manifest | R01–R16 đúng một occurrence/ID | Count16 không phát hiện thay một dòng bằng dòng khác |
| Payload nguồn | K, period, currency, signed integer amount, policy | Tách sai lựa chọn khỏi sai biến đổi |
| Data mode | Snapshot current tổng hợp, không phải dòng delta SAP | Không suy count current từ số ảnh thay đổi |
| Mapping revision | COUNT-009-v1 | Chốt quy tắc leg và phần dư |
| Source minor | VND đồng; USD cent; EUR chỉ xuất hiện ở reject | Không tự dùng một scale cho mọi currency |
| Target grain | K+leg, không gộp source item | Phát hiện “đúng tiền nhưng mất danh tính” |
| Group grain | source/client/company/currency/costCenter | Không so 8 cell với 15 leg như cùng đối tượng |
| Full-scope verdict | HOLD khi R15/R16 chưa có giải quyết được phép | PASS accepted không xóa nghĩa vụ dòng lỗi |

`complete=true` trong mã chỉ là một giả định kiểm soát của gói tổng hợp. Nó không xác minh extractor, bộ lọc SAP, quyền hay tính đầy đủ của nguồn thật. Một header tự khai đầy đủ phải được gắn với evidence nguồn đúng scope/cut khi kiểm một hệ thống thật; không có evidence thì giữ chưa xác minh.

### 4.2. Phương trình count theo tập dòng, không theo niềm tin

1. `N_raw = N_filtered + N_selected`.
2. `N_selected = N_accept + N_reject`.
3. `N_legs = Σ expectedMultiplicity(K)` trên tập accepted.
4. Với mỗi K accepted: tập leg và payload phải khớp expected độc lập; `Σ amount_leg(K)=amount_source(K)`.
5. Tập parent K của legs bằng tập accepted K, không thiếu/thừa; mỗi T đúng một occurrence.
6. Số report cells bằng số group tuple khác nhau trong legs; mọi cell có count/sum và tập contributor đúng.

Công thức 1–2 chỉ có nghĩa khi các lớp disposition **rời nhau và phủ hết** raw. Công thức 3 chỉ có nghĩa khi multiplicity đã là yêu cầu, không được lấy count candidate làm expected. Công thức 4 là điều kiện cần nhưng không thay expected payload: A+100/B−100 vẫn bảo toàn cha nhưng sai quy tắc 60/40.

Không lấy tổng số liệu từ chính output rồi ghi làm baseline “đã khớp”. Bảng expected ở phần 6 là literal do người thiết kế tính trước; oracle dùng nó để phản bác hàm tạo candidate. Nếu thay rule, phải có phiên bản yêu cầu và expected mới được rà soát, không sửa số chuẩn để một lỗi vừa phát hiện biến thành PASS.

Sơ đồ sau là đường kiểm soát của COUNT-009, không phải các trạng thái hoặc tên cột cố định của DTP Monitor. Các nhánh thiếu evidence dừng kết luận; sơ đồ không chỉ thị thực thi bất kỳ thao tác SAP nào.

```mermaid
flowchart TD
    A["Raw: 16 ID trong manifest"] --> B{"Scope company và period?"}
    B -->|Ngoài scope| C["3 FILTERED có reason"]
    B -->|Trong scope| D["13 selected"]
    D --> E{"Currency và policy hợp lệ?"}
    E -->|Không| F["2 REJECT: R15 và R16"]
    E -->|Có| G["11 accepted parent K"]
    G --> H["DIRECT một leg; SPLIT hai leg"]
    H --> I["15 T: kiểm multiplicity và payload"]
    I --> J["Conservation theo cha và currency"]
    J --> K["Nhóm toàn cục: 8 report cells"]
    K --> L["PASS logic và accepted subset"]
    F --> M["HOLD nghiệm thu toàn phạm vi"]
    L --> M
```

## 5. Dữ liệu tổng hợp COUNT-009-v1

### 5.1. Quy ước và toàn bộ raw

Mọi giá trị K là primitive string. Cột source giữ nguyên `S4A` hoặc `S4B`. `fiscalYear=2026`, `ledger=0L` cho tất cả dòng, nhưng vẫn nằm trong K. Item giữ ba chữ số. Amount đã có dấu, không áp D/C lần nữa. Các package P1/P2 ở phần sau chỉ là cách chia artifact này.

| rid | source | client | company | document | item | period | currency | amountMinor | policy |
|---|---|---|---|---|---|---|---|---:|---|
| R01 | S4A | 100 | 1000 | 8001 | 001 | 202612 | VND | 100000 | SPLIT |
| R02 | S4A | 100 | 1000 | 8001 | 002 | 202612 | VND | -20000 | DIRECT_A |
| R03 | S4A | 100 | 1000 | 8002 | 001 | 202612 | VND | 0 | DIRECT_B |
| R04 | S4A | 100 | 1000 | 8003 | 001 | 202612 | USD | 10000 | SPLIT |
| R05 | S4A | 100 | 1000 | 8004 | 001 | 202612 | USD | -2500 | DIRECT_A |
| R06 | S4A | 100 | 2000 | 8001 | 001 | 202612 | VND | 50000 | DIRECT_A |
| R07 | S4A | 100 | 2000 | 8002 | 001 | 202612 | VND | 30000 | SPLIT |
| R08 | S4B | 100 | 1000 | 8001 | 001 | 202612 | VND | 40000 | DIRECT_A |
| R09 | S4A | 200 | 1000 | 8001 | 001 | 202612 | VND | 10000 | DIRECT_B |
| R10 | S4A | 100 | 1000 | 8005 | 001 | 202612 | VND | -10001 | SPLIT |
| R11 | S4A | 100 | 1000 | 8006 | 001 | 202612 | USD | 0 | DIRECT_B |
| R12 | S4A | 100 | 3000 | 8012 | 001 | 202612 | VND | 90000 | DIRECT_A |
| R13 | S4A | 100 | 1000 | 8013 | 001 | 202611 | VND | 7000 | DIRECT_A |
| R14 | S4A | 100 | 3000 | 8014 | 001 | 202611 | VND | 8000 | DIRECT_A |
| R15 | S4A | 100 | 1000 | 8015 | 001 | 202612 | VND | 12345 | UNKNOWN |
| R16 | S4A | 100 | 1000 | 8016 | 001 | 202612 | EUR | 2000 | DIRECT_A |

R01, R06, R08 và R09 trùng document/item/yr/ledger nhưng không cùng K. Gộp theo document/item hoặc coi source/client/company chỉ là nhãn trang trí sẽ mất namespace. R03/R11 là zero có thật trong fixture, không phải dòng lỗi hoặc lệnh xóa.

R15 không có chính sách phân bổ hợp lệ; R16 có currency ngoài hợp đồng. Hai dòng vẫn thuộc scope. Không đổi UNKNOWN thành DIRECT_A và không đổi EUR thành USD/VND. Chúng được giữ REJECT với raw tương ứng, là lý do toàn phạm vi chưa đạt.

### 5.2. Disposition kỳ vọng, độc lập với hàm xử lý

| rid | disposition | reason | expected leg IDs |
|---|---|---|---|
| R01 | ACCEPT | OK | A,B |
| R02 | ACCEPT | OK | D |
| R03 | ACCEPT | OK | D |
| R04 | ACCEPT | OK | A,B |
| R05 | ACCEPT | OK | D |
| R06 | ACCEPT | OK | D |
| R07 | ACCEPT | OK | A,B |
| R08 | ACCEPT | OK | D |
| R09 | ACCEPT | OK | D |
| R10 | ACCEPT | OK | A,B |
| R11 | ACCEPT | OK | D |
| R12 | FILTERED | FILTER_COMPANY | Không có |
| R13 | FILTERED | FILTER_PERIOD | Không có |
| R14 | FILTERED | FILTER_COMPANY | Không có |
| R15 | REJECT | ALLOCATION | Không có |
| R16 | REJECT | CURRENCY | Không có |

Không đếm R14 hai lần. Ở đây thứ tự lựa chọn được kiểm trước validator currency/policy; đây là contract lab chứ không phải tuyên bố mọi hệ thống SAP kiểm lỗi theo cùng thứ tự. Với gói sai schema/manifest, oracle dừng cả gói thay vì âm thầm bỏ qua một phần nguồn.

## 6. Tự tính đầu ra trước khi xem oracle

### 6.1. Từng leg phải có nguồn gốc duy nhất

K của mỗi dòng dưới là K nguyên vẹn ở raw có cùng rid; payload đích giữ period/currency, thêm leg/costCenter và amount phân bổ. Bảng này không được sinh bằng hàm split rồi dùng chính nó làm expected.

| rid | leg | costCenter | currency | amountMinor |
|---|---|---|---|---:|
| R01 | A | CC_A | VND | 60000 |
| R01 | B | CC_B | VND | 40000 |
| R02 | D | CC_A | VND | -20000 |
| R03 | D | CC_B | VND | 0 |
| R04 | A | CC_A | USD | 6000 |
| R04 | B | CC_B | USD | 4000 |
| R05 | D | CC_A | USD | -2500 |
| R06 | D | CC_A | VND | 50000 |
| R07 | A | CC_A | VND | 18000 |
| R07 | B | CC_B | VND | 12000 |
| R08 | D | CC_A | VND | 40000 |
| R09 | D | CC_B | VND | 10000 |
| R10 | A | CC_A | VND | -6000 |
| R10 | B | CC_B | VND | -4001 |
| R11 | D | CC_B | USD | 0 |

Có bốn cha SPLIT và bảy cha DIRECT: `4×2 + 7×1 = 15` legs. Count tăng từ 11 lên 15 là dự kiến. Không gọi bốn dòng tăng là “bốn duplicate”, vì mỗi T khác nhau và hai phần của một cha có vai trò được đặc tả.

Hai leg zero vẫn phải tồn tại. Nếu bỏ R03D, còn 14 T nhưng tiền không đổi; nếu bỏ cả R03D/R11D, còn 13 T nhưng VND/USD vẫn khớp. Số tiền không thay thế bằng chứng existence.

### 6.2. Các số kiểm soát tiền và count

| Biên | Dòng/đơn vị đếm | VND | USD-cent | EUR-cent | Ý nghĩa |
|---|---:|---:|---:|---:|---|
| Raw | 16 rid | 317344 | 7500 | 2000 | Artifact đầu vào tổng hợp |
| FILTERED | 3 rid | 105000 | 0 | 0 | R12,R13,R14 ngoài scope |
| Selected | 13 rid | 212344 | 7500 | 2000 | Còn cả R15,R16 lỗi |
| ACCEPT | 11 rid | 199999 | 7500 | 0 | Có thể tạo target candidate |
| REJECT | 2 rid | 12345 | 0 | 2000 | Chưa giải quyết trong v1 |
| Target candidate | 15 T | 199999 | 7500 | 0 | Giữ tổng accepted theo currency |
| Report cells | 8 nhóm | 199999 | 7500 | 0 | Đã đổi grain có chủ đích |

Các số 0 trong bảng kiểm soát nghĩa là bucket không có giá trị cộng ở biên đó, không phải có một dòng zero cho mọi currency. Cần dùng bảng raw/legs để biết zero nào là bản ghi thật. EUR chỉ có R16 bị reject; không tạo một target EUR zero giả để làm đủ cột.

Tính VND accepted: `100000−20000+0+50000+30000+40000+10000−10001=199999`. USD accepted: `10000−2500+0=7500` cent. VND raw: `199999+90000+7000+8000+12345=317344`. Không cộng `317344+7500+2000` thành một “tổng tiền” vì ba đơn vị khác nhau.

### 6.3. Tám ô tổng hợp và contributor count

| source | client | company | currency | costCenter | legCount | amountMinor |
|---|---|---|---|---|---:|---:|
| S4A | 100 | 1000 | VND | CC_A | 3 | 34000 |
| S4A | 100 | 1000 | VND | CC_B | 3 | 35999 |
| S4A | 100 | 1000 | USD | CC_A | 2 | 3500 |
| S4A | 100 | 1000 | USD | CC_B | 2 | 4000 |
| S4A | 100 | 2000 | VND | CC_A | 2 | 68000 |
| S4A | 100 | 2000 | VND | CC_B | 1 | 12000 |
| S4B | 100 | 1000 | VND | CC_A | 1 | 40000 |
| S4A | 200 | 1000 | VND | CC_B | 1 | 10000 |

Ví dụ cell đầu có R01A=60000, R02D=−20000, R10A=−6000, tổng 34000. Cell thứ hai có R01B=40000, R03D=0, R10B=−4001, tổng 35999. Đổi R03D thành một T khác mang cùng zero sẽ không đổi cả count/sum hai cell nếu chọn cùng group, nhưng vẫn làm sai lineage.

### 6.4. Package không phải grain báo cáo toàn cục

Chia P1=R01–R08 và P2=R09–R16. Không một rid nào được ở hai package trong phép chia này.

| Package | raw | selected | accepted | rejected | filtered | legs | local cells | VND accepted | USD-cent accepted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 | 8 | 8 | 8 | 0 | 0 | 11 | 7 | 200000 | 7500 |
| P2 | 8 | 5 | 3 | 2 | 3 | 4 | 4 | -1 | 0 |
| Toàn tập | 16 | 13 | 11 | 2 | 3 | 15 | 8 | 199999 | 7500 |

Có thể cộng raw/legs ở đây vì package rời nhau và không thay cardinality của từng cha. Không cộng `7+4` để kết luận 11 group toàn cục: ba group tuple xuất hiện ở cả hai package. Khi nhóm lại trên union legs, các tuple đó phải hợp nhất, count contributor và sum phải cộng đúng.

SAP mô tả xử lý package và runtime ở Transformation, đồng thời có lựa chọn gom dữ liệu theo key khi extraction. Những chi tiết đó phải kiểm theo release; chúng không tạo một bảo đảm rằng thay package size sẽ giữ kết quả nếu logic phụ thuộc package hoặc thứ tự. Trong fixture, hàm biến đổi từng cha không dùng trạng thái package, nên đổi cách chia là một invariant cần kiểm trong bộ nhớ, không phải kiểm hiệu năng hay đồng thời SAP. [SAP Learning: Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731)

## 7. Oracle tự chứa, chỉ xử lý object trong bộ nhớ

Mã dưới dùng Node.js, không import module, không có network, filesystem, database hoặc câu lệnh SAP. Nó tạo candidate từ raw rồi so với literal expected, kiểm schema/manifest, provenance, multiplicity, payload và groups. Ca sai nằm trên bản sao; dữ liệu đầu vào phải bất biến.

`rid` chỉ nối bảng fixture để expected giữ gọn. Expected giữ K literal riêng, không đọc K từ candidate hoặc từ hàm transform. `parentK` trên target là evidence lab, không phải thiết kế trường bắt buộc của SAP. Hai con trỏ kiểm tra khác nhau là `rid` để truy dòng fixture và T để xác định grain đích; chúng phải cùng khớp.

```javascript
"use strict";
// COUNT-009-v1: no imports, network, files, database, or SAP runtime.
let checks=0;
const ok=(x,m)=>{checks++;if(!x)throw Error("ASSERT:"+m);};
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const cp=x=>structuredClone(x);
const fail=c=>{throw Error(c);};
const tuple=x=>JSON.stringify(x);
const required=(x,fields)=>x&&typeof x==="object"&&!Array.isArray(x)&&
  eq(Object.keys(x).sort(),[...fields].sort());
const own=(a,i)=>Object.prototype.hasOwnProperty.call(a,i);
const denseStrings=(a,n)=>Array.isArray(a)&&a.length===n&&
  Array.from({length:n},(_,i)=>i).every(i=>own(a,i)&&
    typeof a[i]==="string"&&a[i].length>0);
const source=[
 ["R01",["S4A","100","1000","2026","8001","001","0L"],"202612","VND",100000,"SPLIT"],
 ["R02",["S4A","100","1000","2026","8001","002","0L"],"202612","VND",-20000,"DIRECT_A"],
 ["R03",["S4A","100","1000","2026","8002","001","0L"],"202612","VND",0,"DIRECT_B"],
 ["R04",["S4A","100","1000","2026","8003","001","0L"],"202612","USD",10000,"SPLIT"],
 ["R05",["S4A","100","1000","2026","8004","001","0L"],"202612","USD",-2500,"DIRECT_A"],
 ["R06",["S4A","100","2000","2026","8001","001","0L"],"202612","VND",50000,"DIRECT_A"],
 ["R07",["S4A","100","2000","2026","8002","001","0L"],"202612","VND",30000,"SPLIT"],
 ["R08",["S4B","100","1000","2026","8001","001","0L"],"202612","VND",40000,"DIRECT_A"],
 ["R09",["S4A","200","1000","2026","8001","001","0L"],"202612","VND",10000,"DIRECT_B"],
 ["R10",["S4A","100","1000","2026","8005","001","0L"],"202612","VND",-10001,"SPLIT"],
 ["R11",["S4A","100","1000","2026","8006","001","0L"],"202612","USD",0,"DIRECT_B"],
 ["R12",["S4A","100","3000","2026","8012","001","0L"],"202612","VND",90000,"DIRECT_A"],
 ["R13",["S4A","100","1000","2026","8013","001","0L"],"202611","VND",7000,"DIRECT_A"],
 ["R14",["S4A","100","3000","2026","8014","001","0L"],"202611","VND",8000,"DIRECT_A"],
 ["R15",["S4A","100","1000","2026","8015","001","0L"],"202612","VND",12345,"UNKNOWN"],
 ["R16",["S4A","100","1000","2026","8016","001","0L"],"202612","EUR",2000,"DIRECT_A"]
].map(([rid,key,period,currency,amountMinor,policy])=>
  ({rid,key,period,currency,amountMinor,policy}));
const header={caseId:"COUNT-009-v1",complete:true,
  companies:["1000","2000"],period:"202612",
  ids:["R01","R02","R03","R04","R05","R06","R07","R08",
       "R09","R10","R11","R12","R13","R14","R15","R16"]};
// Independent expected parents. Never derived from source or transform.
const parents={
 R01:["S4A","100","1000","2026","8001","001","0L"],
 R02:["S4A","100","1000","2026","8001","002","0L"],
 R03:["S4A","100","1000","2026","8002","001","0L"],
 R04:["S4A","100","1000","2026","8003","001","0L"],
 R05:["S4A","100","1000","2026","8004","001","0L"],
 R06:["S4A","100","2000","2026","8001","001","0L"],
 R07:["S4A","100","2000","2026","8002","001","0L"],
 R08:["S4B","100","1000","2026","8001","001","0L"],
 R09:["S4A","200","1000","2026","8001","001","0L"],
 R10:["S4A","100","1000","2026","8005","001","0L"],
 R11:["S4A","100","1000","2026","8006","001","0L"]
};
const expected=[
 ["R01","A","CC_A","VND",60000],["R01","B","CC_B","VND",40000],
 ["R02","D","CC_A","VND",-20000],["R03","D","CC_B","VND",0],
 ["R04","A","CC_A","USD",6000],["R04","B","CC_B","USD",4000],
 ["R05","D","CC_A","USD",-2500],["R06","D","CC_A","VND",50000],
 ["R07","A","CC_A","VND",18000],["R07","B","CC_B","VND",12000],
 ["R08","D","CC_A","VND",40000],["R09","D","CC_B","VND",10000],
 ["R10","A","CC_A","VND",-6000],["R10","B","CC_B","VND",-4001],
 ["R11","D","CC_B","USD",0]
].map(([rid,leg,costCenter,currency,amountMinor])=>({
 rid,parentK:[...parents[rid]],key:[...parents[rid],leg],
 period:"202612",currency,costCenter,amountMinor
}));
const expectedDisposition=[
 ["R01","ACCEPT","OK"],["R02","ACCEPT","OK"],["R03","ACCEPT","OK"],
 ["R04","ACCEPT","OK"],["R05","ACCEPT","OK"],["R06","ACCEPT","OK"],
 ["R07","ACCEPT","OK"],["R08","ACCEPT","OK"],["R09","ACCEPT","OK"],
 ["R10","ACCEPT","OK"],["R11","ACCEPT","OK"],
 ["R12","FILTERED","FILTER_COMPANY"],["R13","FILTERED","FILTER_PERIOD"],
 ["R14","FILTERED","FILTER_COMPANY"],["R15","REJECT","ALLOCATION"],
 ["R16","REJECT","CURRENCY"]
];
const expectedGroups=[
 ["S4A","100","1000","VND","CC_A",3,34000],
 ["S4A","100","1000","VND","CC_B",3,35999],
 ["S4A","100","1000","USD","CC_A",2,3500],
 ["S4A","100","1000","USD","CC_B",2,4000],
 ["S4A","100","2000","VND","CC_A",2,68000],
 ["S4A","100","2000","VND","CC_B",1,12000],
 ["S4B","100","1000","VND","CC_A",1,40000],
 ["S4A","200","1000","VND","CC_B",1,10000]
].map(([s,c,co,cu,cc,count,sum])=>({g:[s,c,co,cu,cc],count,sum}));
const expectedMultiplicity={
 R01:2,R02:1,R03:1,R04:2,R05:1,R06:1,
 R07:2,R08:1,R09:1,R10:2,R11:1
};
function validateRows(rows){
 if(!Array.isArray(rows))fail("SCHEMA_ROWS");
 const ids=new Set(),ks=new Set();
 for(let i=0;i<rows.length;i++){
  if(!own(rows,i))fail("SCHEMA_ROWS");
  const r=rows[i];
  if(!required(r,["rid","key","period","currency","amountMinor","policy"]))
   fail("SCHEMA_ROW");
  if(typeof r.rid!=="string"||!/^R\d{2}$/.test(r.rid))fail("SCHEMA_RID");
  if(ids.has(r.rid))fail("DUPLICATE_RID");
  ids.add(r.rid);
  if(!denseStrings(r.key,7))fail("SCHEMA_KEY");
  const patterns=[/^S4[AB]$/,/^\d{3}$/,/^\d{4}$/,/^\d{4}$/,
                  /^\d{4}$/,/^\d{3}$/,/^0L$/];
  if(!patterns.every((p,j)=>p.test(r.key[j])))fail("SCHEMA_KEY");
  if(ks.has(tuple(r.key)))fail("DUPLICATE_SOURCE_K");
  ks.add(tuple(r.key));
  if(typeof r.period!=="string"||!/^2026(0[1-9]|1[0-2])$/.test(r.period))
   fail("SCHEMA_PERIOD");
  if(typeof r.currency!=="string"||!/^[A-Z]{3}$/.test(r.currency))
   fail("SCHEMA_CURRENCY");
  if(typeof r.amountMinor!=="number"||!Number.isSafeInteger(r.amountMinor)||
     Math.abs(r.amountMinor)>1000000000)fail("SCHEMA_AMOUNT");
  if(typeof r.policy!=="string"||r.policy.length===0)fail("SCHEMA_POLICY");
 }
}
function validateHeader(rows,h){
 if(!required(h,["caseId","complete","companies","period","ids"])||
    h.caseId!=="COUNT-009-v1"||h.complete!==true||
    !eq(h.companies,["1000","2000"])||h.period!=="202612"||
    !eq(h.ids,["R01","R02","R03","R04","R05","R06","R07","R08",
               "R09","R10","R11","R12","R13","R14","R15","R16"]))
  fail("MANIFEST");
 if(!eq(rows.map(r=>r.rid).sort(),[...h.ids].sort()))fail("MANIFEST_COVERAGE");
}
function classify(rows){
 validateRows(rows);
 const out={dispositions:[],accepted:[],rejected:[],filtered:[],legs:[]};
 for(const r of rows){
  let status="ACCEPT",reason="OK";
  if(!["1000","2000"].includes(r.key[2])){
   status="FILTERED";reason="FILTER_COMPANY";
  }else if(r.period!=="202612"){
   status="FILTERED";reason="FILTER_PERIOD";
  }else if(!["VND","USD"].includes(r.currency)){
   status="REJECT";reason="CURRENCY";
  }else if(!["DIRECT_A","DIRECT_B","SPLIT"].includes(r.policy)){
   status="REJECT";reason="ALLOCATION";
  }
  out.dispositions.push([r.rid,status,reason]);
  if(status==="FILTERED"){out.filtered.push(cp(r));continue;}
  if(status==="REJECT"){out.rejected.push(cp(r));continue;}
  out.accepted.push(cp(r));
  const pieces=r.policy==="SPLIT"?
    [["A","CC_A",Math.trunc(r.amountMinor*3/5)],
     ["B","CC_B",r.amountMinor-Math.trunc(r.amountMinor*3/5)]]:
    [["D",r.policy==="DIRECT_A"?"CC_A":"CC_B",r.amountMinor]];
  for(const [leg,costCenter,amountMinor] of pieces)out.legs.push({
   rid:r.rid,parentK:[...r.key],key:[...r.key,leg],
   period:r.period,currency:r.currency,costCenter,amountMinor
  });
 }
 return out;
}
function run(rows,h){
 validateRows(rows);validateHeader(rows,h);return classify(rows);
}
const canonical=xs=>[...xs].sort((a,b)=>tuple(a).localeCompare(tuple(b)));
const payload=r=>[r.rid,r.parentK,r.key,r.period,r.currency,r.costCenter,r.amountMinor];
function diff(actual,wanted){
 const a=new Map(),w=new Map(wanted.map(r=>[tuple(r.key),r]));
 let duplicates=0;
 for(const r of actual){
  const k=tuple(r.key);if(a.has(k))duplicates++;else a.set(k,r);
 }
 const missing=[...w.keys()].filter(k=>!a.has(k));
 const extra=[...a.keys()].filter(k=>!w.has(k));
 const changed=[...w.keys()].filter(k=>a.has(k)&&!eq(payload(a.get(k)),payload(w.get(k))));
 return {missing,extra,changed,duplicates};
}
const clean=d=>d.missing.length===0&&d.extra.length===0&&
 d.changed.length===0&&d.duplicates===0;
function money(rows){
 const m={};for(const r of rows)m[r.currency]=(m[r.currency]??0)+r.amountMinor;
 return Object.fromEntries(Object.entries(m).sort());
}
function groups(rows){
 const m=new Map();
 for(const r of rows){
  const g=[r.key[0],r.key[1],r.key[2],r.currency,r.costCenter],k=tuple(g);
  const v=m.get(k)??{g,count:0,sum:0};v.count++;v.sum+=r.amountMinor;m.set(k,v);
 }
 return canonical([...m.values()]);
}
function sameGroups(a,b){return eq(groups(a),groups(b));}
function parentTotals(rows){
 const m={};for(const r of rows){
  m[r.rid]??={count:0,sum:0};m[r.rid].count++;m[r.rid].sum+=r.amountMinor;
 }return m;
}
function errorCase(rows,h,code){
 const before=JSON.stringify([rows,h]);let got="NO_ERROR";
 try{run(rows,h);}catch(e){got=e.message;}
 ok(got===code,"negative "+code+" got "+got);
 ok(JSON.stringify([rows,h])===before,"negative input immutable "+code);
}
const frozen=JSON.stringify([source,header,parents,expected,
 expectedDisposition,expectedGroups,expectedMultiplicity]);
const result=run(source,header);
ok(eq(canonical(result.dispositions),canonical(expectedDisposition)),"all dispositions");
ok(eq([source.length,result.accepted.length,result.rejected.length,
       result.filtered.length,result.legs.length],[16,11,2,3,15]),"counts");
ok(16===3+13&&13===11+2&&15===7+4*2,"count equations");
ok(clean(diff(result.legs,expected)),"full target rows");
ok(new Set(result.legs.map(r=>tuple(r.parentK))).size===11,"parent K coverage");
ok(eq(money(source),{EUR:2000,USD:7500,VND:317344}),"raw money");
ok(eq(money(result.accepted),{USD:7500,VND:199999}),"accepted money");
ok(eq(money(result.rejected),{EUR:2000,VND:12345}),"reject money");
ok(eq(money(result.filtered),{VND:105000}),"filtered money");
ok(eq(money(result.legs),{USD:7500,VND:199999}),"target money");
ok(eq(groups(result.legs),canonical(expectedGroups)),"eight groups independent");
const totals=parentTotals(result.legs);
for(const r of result.accepted){
 ok(totals[r.rid].count===expectedMultiplicity[r.rid],"multiplicity "+r.rid);
 ok(totals[r.rid].sum===r.amountMinor,"conservation "+r.rid);
}
ok(eq(result.legs.filter(r=>r.rid==="R10").map(r=>r.amountMinor),[-6000,-4001]),
 "negative residual");
const p1=source.slice(0,8),p2=source.slice(8);
const a=classify(p1),b=classify(p2);
ok(eq([p1.length,a.accepted.length,a.rejected.length,a.filtered.length,
 a.legs.length,groups(a.legs).length],[8,8,0,0,11,7]),"P1");
ok(eq([p2.length,b.accepted.length,b.rejected.length,b.filtered.length,
 b.legs.length,groups(b.legs).length],[8,3,2,3,4,4]),"P2");
ok(eq(money(a.legs),{USD:7500,VND:200000}),"P1 money");
ok(eq(money(b.legs),{USD:0,VND:-1}),"P2 money");
ok(clean(diff([...a.legs,...b.legs],expected)),"package union exact");
const ga=new Set(groups(a.legs).map(x=>tuple(x.g)));
const gb=new Set(groups(b.legs).map(x=>tuple(x.g)));
ok([...ga].filter(x=>gb.has(x)).length===3,"three shared groups");
ok(groups([...a.legs,...b.legs]).length===8,"not eleven global cells");
ok(clean(diff(run([...source].reverse(),header).legs,expected)),"order independent");
ok(clean(diff(classify(source.filter((_,i)=>i%2===0)).legs.concat(
 classify(source.filter((_,i)=>i%2===1)).legs),expected)),"alternate partition");
// Each candidate below is a separate mutation of the independent expected.
const noZero=expected.filter(r=>r.rid!=="R03");
ok(eq(money(noZero),money(expected))&&!clean(diff(noZero,expected)),
 "missing zero caught despite money");
const doubleZero=[...cp(expected),cp(expected.find(r=>r.rid==="R03"))];
ok(eq(money(doubleZero),money(expected))&&diff(doubleZero,expected).duplicates===1,
 "duplicate zero caught");
const wrongK=cp(expected);const wz=wrongK.find(r=>r.rid==="R03");
wz.key[4]="8999";wz.parentK[4]="8999";
const dk=diff(wrongK,expected);
ok(wrongK.length===15&&eq(money(wrongK),money(expected))&&
 dk.missing.length===1&&dk.extra.length===1,"substituted zero K caught");
const intra=cp(expected);
intra.find(r=>r.rid==="R01"&&r.key[7]==="A").amountMinor+=100;
intra.find(r=>r.rid==="R02").amountMinor-=100;
ok(eq(money(intra),money(expected))&&sameGroups(intra,expected),"intra group totals match");
ok(diff(intra,expected).changed.length===2,"intra group payload differs");
ok(parentTotals(intra).R01.sum===100100&&parentTotals(intra).R02.sum===-20100,
 "per parent catches intra group offset");
const splitWrong=cp(expected);
splitWrong.find(r=>r.rid==="R01"&&r.key[7]==="A").amountMinor+=100;
splitWrong.find(r=>r.rid==="R01"&&r.key[7]==="B").amountMinor-=100;
ok(parentTotals(splitWrong).R01.sum===100000&&eq(money(splitWrong),money(expected)),
 "wrong split conserves parent");
ok(!sameGroups(splitWrong,expected)&&diff(splitWrong,expected).changed.length===2,
 "literal split and group catch wrong split");
const swapped=cp(expected);
swapped.find(r=>r.rid==="R01"&&r.key[7]==="A").parentK=[...parents.R02];
ok(eq(money(swapped),money(expected))&&diff(swapped,expected).changed.length===1,
 "parent provenance caught");
const forced=cp(source);forced.find(r=>r.rid==="R15").policy="DIRECT_A";
const fr=run(forced,header);
ok(fr.legs.length===16&&eq(money(fr.legs),{USD:7500,VND:212344})&&
 !eq(canonical(fr.dispositions),canonical(expectedDisposition)),"default changes contract");
let bad=cp(source);bad[1].rid="R01";errorCase(bad,header,"DUPLICATE_RID");
bad=cp(source);delete bad[0].key[5];errorCase(bad,header,"SCHEMA_KEY");
bad=cp(source);bad[0].amountMinor="100000";errorCase(bad,header,"SCHEMA_AMOUNT");
bad=cp(source);bad[0].amountMinor=Number.MAX_SAFE_INTEGER;errorCase(bad,header,"SCHEMA_AMOUNT");
bad=cp(source);bad[0].currency=["VND"];errorCase(bad,header,"SCHEMA_CURRENCY");
bad=cp(source);bad[0].key[1]=100;errorCase(bad,header,"SCHEMA_KEY");
bad=cp(source);bad[1].key=cp(bad[0].key);errorCase(bad,header,"DUPLICATE_SOURCE_K");
bad=cp(source);bad[0].period="202613";errorCase(bad,header,"SCHEMA_PERIOD");
bad=cp(source);bad[0].policy=null;errorCase(bad,header,"SCHEMA_POLICY");
bad=cp(source);bad.pop();errorCase(bad,header,"MANIFEST_COVERAGE");
const incomplete=cp(header);incomplete.complete=false;errorCase(source,incomplete,"MANIFEST");
const filterChanged=cp(header);filterChanged.companies=["1000"];
errorCase(source,filterChanged,"MANIFEST");
const unsafe=cp(source);unsafe[0].unexpected=true;errorCase(unsafe,header,"SCHEMA_ROW");
const sparse=cp(source);delete sparse[0];errorCase(sparse,header,"SCHEMA_ROWS");
ok(JSON.stringify([source,header,parents,expected,
 expectedDisposition,expectedGroups,expectedMultiplicity])===frozen,"all originals unchanged");
console.log("PASS "+checks+" checks; 16=3+11+2; 15 legs/11 parents/8 cells; "+
 "VND199999/USD7500 cent; full scope HOLD two rejects");
```

Oracle dự kiến in `PASS 82 checks` cùng các số kiểm soát 15 legs/11 parents/8 cells. Con số 82 là số assertion của đúng bản mã này, không phải số bản ghi đã nạp SAP. Các ca âm đếm riêng assertion đúng mã lỗi và assertion input bất biến. Không sửa expected sau khi thấy output chỉ để giữ số 82.

Bộ kiểm có chủ ý không tái hiện toàn bộ schema SAP, số thập phân vật lý, mức isolation, độ bền, đồng thời hoặc khôi phục request. Amount được giới hạn trong miền lab để phép nhân 3 và cộng nhóm dùng Number vẫn chính xác; không lấy bound đó làm precision của một key figure thật. Phép chia 3/5 dùng trunc-toward-zero theo yêu cầu riêng, không chứng minh một rule standard nào đã thực thi đúng trên ABAP/HANA. `diff` chỉ so shape target cố định đã kê; nó không phải validator tổng quát cho mọi object tùy ý hoặc mọi field mở rộng.


## 8. Đọc kết quả theo biên và khoanh vùng lỗi

### 8.1. Dùng biên sai đầu tiên để định vị

Nếu raw manifest không phủ đúng R01–R16, dừng ngay ở tính đầy đủ artifact. Không tiếp tục bằng 15 raw còn lại rồi tuyên bố 15 target “khớp count”. Thiếu đầu vào và lỗi biến đổi là hai loại sự cố khác nhau, cần evidence và người chịu trách nhiệm khác nhau.

Nếu raw đủ nhưng selected có 12 thay vì13, so tập rid ngoài/in scope. Một lỗi hay gặp là lọc currency trước và biến R16 thành ngoài phạm vi. Count final có thể trông sạch hơn nhưng yêu cầu bị thay đổi ngầm. Phải ghi biên selection sai, không điều chỉnh denominator theo candidate.

Nếu accepted đủ11 nhưng legs14, kiểm multiplicity theo K trước. Có thể mất một leg của cha SPLIT hoặc bỏ một DIRECT zero. Nếu legs15 nhưng parentK chỉ10, rất có thể một cha biến mất và một cha khác có leg thừa. Sau đó kiểm tập T và payload để chỉ ra chính xác chỗ sai.

Nếu legs/T/parent đều đúng nhưng tiền sai, kiểm signed value và split residual ở từng cha. Nếu tiền đúng mà costCenter group sai, kiểm mapping payload hoặc phần phân bổ. Nếu cả group đúng mà full-row diff vẫn sai, có thể lỗi bù trừ giữa hai T trong cùng group. Không dừng ở chỉ số tổng hợp đầu tiên khớp.

| Biên sai đầu tiên | Câu hỏi để phân biệt | Evidence cần giữ trong lab |
|---|---|---|
| Raw manifest | Thiếu ID, trùng ID hay raw payload đổi? | Tập ID và hash/phiên bản artifact nếu có |
| Selection | Sai scope hay sai reason priority? | Header/filter và disposition từng rid |
| Validation | Reject bị default hay accept bị loại? | Raw và reason/contract revision |
| Expansion | Thiếu leg hay fan-out ngoài hợp đồng? | K cha, tập leg mong đợi/actual và payload |
| Candidate | Sai T, namespace hay value? | Missing/extra/duplicate/mismatch theo T |
| Reporting | Đúng chi tiết nhưng group tuple hoặc measure sai? | Contributor T của từng cell và count/sum |

Không tự chữa dữ liệu để thực hiện điều tra. Trong bài không có thao tác sửa source, thay rule, chạy lại request hoặc xóa candidate trong hệ thống. Hồ sơ chỉ chỉ ra điều gì được chứng minh và đề xuất nơi cần kiểm trong một nhiệm vụ được phê duyệt riêng.

### 8.2. Màu kỹ thuật và completeness là hai chiều

Một artifact kỹ thuật có trạng thái thành công chỉ trả lời phần được định nghĩa bởi cơ chế đó. Ở COUNT-009, ngay cả candidate accepted đúng toàn bộ, full scope vẫn có R15/R16 chưa giải quyết. Phán quyết thích hợp là **PASS cho logic và tập accepted đã đối chiếu; HOLD cho nghiệm thu toàn phạm vi**.

Không gọi `HOLD` là lỗi của JavaScript khi oracle đã làm đúng yêu cầu. Đó là trạng thái nghiệp vụ/evidence của gói được giao. Ngược lại, một hàm chạy không exception không đủ thành PASS nếu nó sinh14 legs do bỏ zero. Tách `executed`, `logic matched`, `accepted subset matched` và `full scope ready` giúp người đọc hiểu chính xác đã đạt gì.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc chỉ số bị qua mặt | Phép kiểm bắt lỗi | Cách sửa cụ thể trong hồ sơ |
|---|---|---|---|
| Bỏ R03D zero | VND/USD không đổi nhưng một cha biến mất | Tập T, parent coverage, existence/count | Giữ R03D=0 theo expected; không dùng amount khác zero làm điều kiện tồn tại |
| Bỏ R03D rồi lặp R02D | Legs vẫn 15 nhưng multiplicity và tiền sai | Duplicate, multiplicity và payload/tổng | Khôi phục đúng T thiếu và loại occurrence thừa trong ứng viên kiểm thử; không Map hóa trước khi kiểm trùng |
| Thay K R03D bằng K khác cùng zero | Count 15, tổng tiền và group có thể giữ nguyên | Missing/extra T và lineage | So đủ K bảy chiều cùng leg/rid/parentK, không nghiệm thu bằng cardinality của tập khóa |
| R01A+100, R01B−100 | Bảo toàn tiền cha/currency nhưng sai 60/40 | Expected split payload và group | Dùng A=trunc(amount×3/5), B=amount−A; so từng leg với literal, không chỉ so tổng cha |
| R01A+100, R02D−100 | Count, currency và mọi group count/sum vẫn đúng | Full-row payload theo T | So từng amount theo T và conservation riêng R01/R02; không điều chỉnh baseline theo tổng khớp |
| Đảo rid/parent giữa legs cùng group | Tổng/count/group không đổi nhưng sai nguồn gốc | ParentK/rid/K association | Giữ đường nối raw rid→K→T đã đóng băng, so cả payload lineage thay vì chỉ T |
| Lookup trả hai hàng cho một leg | Zero lặp có thể không đổi SUM | Uniqueness T và multiplicity | Yêu cầu lookup đúng cardinality; giữ HOLD khi nhiều kết quả thay vì lấy first/last hoặc tự dedup |
| Gộp chỉ theo document/item | Tổng có thể đúng nhưng mất source/client/company | Full K và parent coverage | Giữ namespace trong K; dùng R01/R06/R08/R09 làm cặp phản chứng trước chốt khóa |
| Cộng local cells 7+4 thành 11 toàn cục | Cùng tuple bị đếm nhiều lần dù tiền đúng | Group tuple union và expected 8 cells | Hợp nhất tuple rồi cộng contributor count/sum; nêu rõ ba tuple giao thay vì cộng distinct count |
| Đổi R15 thành DIRECT_A để bỏ reject | Candidate thêm tiền ngoài contract và che unresolved | Disposition literal và full-scope verdict | Giữ R15 REJECT/ALLOCATION và HOLD; chỉ đánh giá policy mới theo phiên bản được chấp thuận riêng |

Không phải mọi ca đều cần giữ tất cả tổng đúng. Mỗi ca nên xác định chính xác chỉ số nào bị qua mặt và chỉ số nào phát hiện. Một negative test chỉ ghi “FAIL” mà không kiểm mã lỗi, diff hoặc input bất biến có thể tạo cảm giác an toàn giả: hàm có thể thất bại vì một lỗi khác với điều muốn thử.

Phản chứng offset trong cùng group đặc biệt quan trọng. Candidate R01A=60100 và R02D=-20100 vẫn cho cell CC_A=34000, VND199999 và15legs. Parent conservation bắt R01/R02 sai riêng, full-row diff chỉ ra hai T sai. Nếu chỉ kiểm report group, lỗi này không thấy được.

Nếu sửa A/B cùng cha bù trừ, parent conservation vẫn khớp; cần literal split expected. Hai lớp kiểm không dư thừa: conservation chứng minh không mất tiền cha; expected chứng minh quy tắc phân bổ đúng. Không chọn một lớp thay tất cả lớp còn lại.

## 9. Sản phẩm mẫu: hồ sơ đối soát đầu-cuối COUNT-009-v1

### 9.1. Bộ artifact tối thiểu

- Header COUNT-009-v1, scope/filter, mode, source manifest và giới hạn tính đầy đủ.
- Bảng raw bất biến, disposition toàn16rid và reason theo contract.
- Bảng expected15T, candidate15T và diff đủ missing/extra/duplicate/payload.
- Multiplicity theo11K và conservation per-parent, kể cả R03/R11 zero.
- Tám group tuple kèm count/sum và danh sách contributor nếu cần giải trình.
- Bộ ca âm nêu lỗi cố ý, chỉ số còn khớp, chỉ số bắt lỗi và input có bất biến không.
- Kết luận accepted subset riêng với full-scope HOLD, cộng phần release/runtime/quyền chưa kiểm.

Không đính raw thật hoặc log chi tiết cho người không được xem. Khi hiện thực có dữ liệu cá nhân/tài chính, evidence cần phù hợp quyền, mục đích và vòng đời lưu giữ đã được cho phép. Bài không cấp quyền mới, không thay retention và không mặc định giữ mọi raw vô thời hạn.

### 9.2. Một đoạn kết luận mẫu

> COUNT-009-v1 giải trình 16 rid thành 3 FILTERED, 11 ACCEPT và 2 REJECT. Candidate có 15 T/11 parent K với multiplicity và mọi payload khớp expected độc lập; VND 199999 và USD 7500 cent được kiểm riêng. Tám report cell có contributor count/sum đúng; P1/P2 hợp nhất cho cùng candidate, không lấy 11 local cells làm số nhóm toàn cục. Logic fixture và accepted subset đạt; nghiệm thu toàn phạm vi HOLD vì R15/R16 chưa có xử lý hợp lệ. Chưa kiểm metadata, source completeness, quyền, cấu hình, thực thi hoặc runtime SAP thật.

Đoạn này không phải ký duyệt phát hành. Nếu người nhận yêu cầu toàn scope phải không còn dòng lỗi, không được xóa câu HOLD hoặc giảm scope v1 sau khi nhìn kết quả. Một scope mới chỉ được coi là một yêu cầu/phiên bản khác có lý do và phê duyệt thích hợp.

### 9.3. Giới hạn khi nối với SAP

Các số đếm trong oracle là nhãn logic của lesson, không tái tạo bộ đếm monitor, DTIS, recordmode hoặc activation. Muốn so một implementation thật với hợp đồng phải có release/runtime, metadata K/trường, DTP selection, rule groups/routines, target update semantics, quyền và artifact đúng cut. Không có chúng thì giữ các ô evidence là chưa xác minh.

Tài liệu SAP phân biệt rule type với aggregation type và mô tả các lựa chọn như lookup, formula hoặc time distribution. Vì vậy một số dòng tăng/giảm cần giải thích từ thiết kế đang dùng, không suy từ tên “Transformation” rằng luôn1:1. Bài không yêu cầu bật tính năng hoặc viết routine để ép số đếm khớp. [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

### 9.4. Hồ sơ đã điền và bằng chứng nghiệm thu

Nhóm kiểm soát nhận đúng artifact COUNT-009-v1 ở mục 5 để trả lời: vì sao 16 raw tạo 15 ứng viên và chỉ còn 8 ô báo cáo? Nhóm không có metadata, quyền hoặc kết quả thực thi SAP. Hồ sơ sau hoàn tất câu hỏi logic trên dữ liệu cấp, không biến giả định đầy đủ của lab thành bằng chứng nguồn thật.

| Thành phần đã chốt | Kết quả cụ thể | Bằng chứng/điều kiện đạt |
|---|---|---|
| Danh tính và scope | COUNT-009-v1; snapshot tổng hợp; company1000/2000, period202612 | Manifest đúng R01–R16; giữ source/client/year/ledger trong K |
| Phân hoạch raw | 16=3 FILTERED+13 selected; 13=11 ACCEPT+2 REJECT | R12/R14 FILTER_COMPANY, R13 FILTER_PERIOD, R15 ALLOCATION, R16 CURRENCY; mỗi rid có đúng một disposition |
| Quy tắc đổi grain | Bốn SPLIT và bảy DIRECT cho 15 leg | T=K+leg; mỗi T đúng một occurrence; parent coverage bằng đúng 11 K accepted |
| Phân bổ và dấu | R10=-10001 thành A=-6000/B=-4001 VND | Đủ leg theo policy, remainder ở B; conservation riêng từng cha và payload khớp bảng 6.1 |
| Tiền theo biên | Accepted/target/report đều VND199999 và USD7500 cent | Raw/filtered/selected/reject giữ kiểm soát riêng ở mục 6.2; không cộng chéo currency |
| Tổng hợp và package | 8 cell toàn cục; P1 có 7, P2 có 4, giao 3 tuple | Cell CC_A VND S4A/100/1000=34000 từ 3 legs; union package khớp đủ 15 T |
| Chất lượng chi tiết | Missing/extra/changed/duplicate T đều 0 | So candidate với literal độc lập; giữ zero R03D/R11D và association rid/parentK/T |
| Phản chứng | Offset cùng nhóm, split sai, zero mất/trùng, thay K, default và package đều bị bắt | Từng ca có chỉ số còn khớp và phép kiểm phát hiện; input raw/header bất biến |
| Quyết định theo phạm vi | PASS_LOGIC_FIXTURE và accepted subset; HOLD_FULL_SCOPE | R15/R16 còn unresolved; không đổi scope hoặc default để xóa HOLD |
| Khoảng chưa xác minh | Metadata, provider completeness, quyền, source cut, runtime, đích active và Query SAP | Không ghi đã nạp, activation, đo hiệu năng hoặc ký phát hành; cần công việc có phê duyệt riêng |

### 9.5. Vì sao chọn các điểm kiểm này?

1. **Phân hoạch theo rid trước khi đếm đích.** Có đầy đủ 15 T không chứng minh R15/R16 đã xử lý; bảng disposition buộc giữ cả nghĩa vụ còn lại thay vì chỉ nhìn kết quả thuận lợi.
2. **Tách K, T và group tuple.** Một cha SPLIT hợp lệ có hai T nhưng chỉ một K; report group bỏ document/item có chủ đích. Dùng một khóa chung cho ba lớp sẽ gọi nhầm fan-out là duplicate hoặc che mất cha.
3. **Đặt conservation cạnh literal split.** Hai leg sai bù nhau vẫn giữ tiền cha; hai cha sai bù nhau vẫn giữ group. Cả per-parent total lẫn payload từng T đều cần đạt, không lớp nào thay lớp kia.
4. **Hợp nhất package bằng tuple và contributor.** Ba group chung giải thích vì sao 7+4 không phải 11 toàn cục. Hợp nhất phải giữ đồng thời count/sum và tập T đóng góp, tránh chỉ hợp nhất nhãn mà mất leg.
5. **Đóng băng expected và giữ phán quyết theo cổng.** Bản mã đúng làm PASS logic nhưng không tự làm source hoàn tất hoặc runtime được chấp thuận. Mọi yêu cầu đổi policy/scope tạo phiên bản xem xét riêng, không sửa expected sau lỗi.

### 9.6. Ngoại lệ và tiêu chí Given–When–Then

Nếu manifest thiếu R16, dừng ở MANIFEST_COVERAGE thay vì gọi gói không còn reject currency. Nếu candidate chỉ bỏ R03D, FAIL missing T/parent dù tiền vẫn đúng. Nếu đủ accepted nhưng chưa có xử lý R15/R16, giữ HOLD_FULL_SCOPE, không suy từ technical green rằng có thể phát hành. Ba nhánh này là phán quyết trên artifact tổng hợp, không phải hành động retry hay sửa SAP.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ R01–R16 và scope v1 | Phân loại raw theo reason priority | Có đúng 3 FILTERED/11 ACCEPT/2 REJECT; R14 chỉ tính một lần, unresolved được giữ công khai |
| AC2 | Mười một accepted K cùng policy đã chốt | Tạo candidate rồi so grain và payload | Đủ 15 T duy nhất/11 parent; DIRECT1, SPLIT2; mọi K/leg/parentK/period/currency/costCenter/amount đúng expected |
| AC3 | Candidate khớp chi tiết | So conservation và tiền theo biên | Mỗi cha bảo toàn signed amount; VND199999/USD7500 cent riêng; R10 A=-6000/B=-4001, zero có mặt |
| AC4 | P1/P2 rời nhau, phủ đủ raw | Hợp nhất legs và group tuple | Candidate union đúng 15 T; 7+4 local cell có 3 tuple giao thành 8 toàn cục; cell CC_A VND nêu trên 3 legs/34000 |
| AC5 | Candidate R01A+100/R02D−100 hoặc thay K của R03D | So expected độc lập trước khi kết luận từ SUM | Lần lượt changed2 hoặc missing1/extra1; FAIL dù currency/count hoặc group vẫn khớp, baseline không đổi |
| AC6 | Oracle PASS, R15/R16 unresolved và không có evidence SAP | Viết quyết định bàn giao | Chỉ PASS logic/tập accepted; HOLD toàn scope, SAP runtime/quyền/đích thật chưa xác minh; không phát hành hay thao tác thật |

## Bài thực hành

### Bài 1. Viết phương trình count và gọi đúng grain

Đầu vào là16raw, scope và bảng disposition phần5. Không đọc output mã. Hãy ghi lần lượt raw, selected, accepted, rejected, filtered, emitted legs, distinct parentK, distinctT và report cells. Giải thích vì sao `16→13→11→15→8` không tự là lỗi mất dữ liệu và đâu là dấu hiệu toàn scope chưa đạt.

Đầu ra: một bảng có đơn vị đếm của mỗi số, hai phương trình phân hoạch và một kết luận không quá năm câu.

### Bài 2. Tính phân bổ và chứng minh không áp dấu hai lần

Dùng R01,R04,R10 và chính sách3/5 trunc-toward-zero. Tính hai leg từng cha, ghi rõ đơn vị. So trường hợp dùng floor cho R10. Sau đó giải thích nếu một người lấy absolute của R10 rồi phân bổ, lớp kiểm nào phát hiện dấu sai.

Đầu ra: bảng sáu leg đúng, cặp sai do floor và ba loại kiểm (conservation, payload, currency total) bắt được hoặc không bắt được từng lỗi.

### Bài 3. Đủ count và tổng vẫn chưa đủ

Từ expected15legs, tạo hai candidate độc lập: (a) tăng R01A100 và giảm R02D100; (b) tăng R01A100 và giảm R01B100. Tính count, tổng VND/USD, parent conservation và các cell bị ảnh hưởng. Không trộn hai candidate thành một trường hợp.

Đầu ra: mỗi candidate một bảng chỉ số còn khớp, danh sách T sai, và phán quyết. Nêu vì sao kiểm group không thay full-row diff.

### Bài 4. Zero, occurrence và khóa

Ba candidate độc lập: bỏ R03D; lặp thêm R03D; thay K R03D bằng K mới giữ cùng rid/group/value zero. Dự đoán count occurrence, distinctT, distinct parentK và tổng tiền. Giải thích vì sao `COUNT(DISTINCT T)` một mình không bắt được occurrence lặp.

Đầu ra: ba dòng kết quả và bộ kiểm tối thiểu để cả ba không bị PASS nhầm.

### Bài 5. Package cells không cộng như số dòng

Dùng P1/P2 phần6.4. Chỉ ra ba group tuple chung giữa hai package, giải thích `7+4−3=8`. Hãy tính lại count/sum cell S4A/100/1000/VND/CC_A từ đóng góp từng package và so phép nhóm toàn tập.

Đầu ra: ba tuple giao, phép tính cell trên và một điều kiện khiến việc cộng raw/legs giữa package cũng không còn hợp lệ.

### Bài 6. Lọc ngoài scope khác reject trong scope

Một người đánh R16 là FILTER_CURRENCY rồi nói “accepted đủ, không còn reject currency”. Người khác default R15 thành DIRECT_A để đủ nguồn. Hãy phân tích hai đề xuất độc lập; số dòng và tiền phát sinh có thể là bao nhiêu, và contract nào bị thay đổi.

Đầu ra: reason đúng cho R12–R16, phương trình đúng và một đoạn giữ HOLD không đổ lỗi cho oracle.

### Bài 7. Thử âm có giá trị bằng chứng

Dự đoán cổng từ chối khi: raw có cùng rid hai lần; một key array khuyết item; header complete=false; split amount có dạng string; actual có T đúng nhưng parentK đổi. Nêu phép kiểm input bất biến nên so phần nào. Không cần và không được truy vấn SAP.

Đầu ra: tên lỗi hoặc nhóm diff mong đợi cho năm ca, và lý do không chỉ kiểm “có exception”.

### Bài 8. Soạn hồ sơ bàn giao ngắn

Viết tối đa12dòng bàn giao COUNT-009-v1. Phải có scope/mode, grainK/T/group,16=3+11+2,15legs/11parents, tiền riêng từngcurrency,8cells/11local cells, negative controls và full-scope HOLD. Không có khẳng định đã nạp SAP hoặc kiểm quyền/runtime.

Đầu ra: hồ sơ đủ để người khác phân biệt PASS logic với nghiệm thu toàn nguồn, cùng một câu nêu điều kiện cần bổ sung trước công việc runtime được phép riêng.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và cách giải cho tám bài thực hành</summary>

### Đáp án 1

| Biên | Giá trị | Đơn vị |
|---|---:|---|
| Raw | 16 | rid occurrence,16ID duy nhất |
| Filtered | 3 | rid ngoài scope |
| Selected | 13 | rid trong scope |
| Accept | 11 | K cha hợp lệ |
| Reject | 2 | rid trong scope chưa hợp lệ |
| Emitted | 15 | leg occurrence,15T duy nhất |
| Distinct target keys | 15 | T khác nhau; kiểm riêng occurrence để thấy T lặp |
| Parent coverage | 11 | K cha khác nhau |
| Report | 8 | group tuple toàn cục |

`16=3+13`; `13=11+2`; `15=7×1+4×2`. Việc đổi số dòng có lý do riêng tại mỗi biên. Full scope vẫn HOLD vì R15/R16 chưa có xử lý hợp lệ; không coi11accepted là toàn bộ13selected.

### Đáp án 2

| Cha | Leg | Cost center | amountMinor | Đơn vị |
|---|---|---|---:|---|
| R01 | A | CC_A | 60000 | VND |
| R01 | B | CC_B | 40000 | VND |
| R04 | A | CC_A | 6000 | USD-cent |
| R04 | B | CC_B | 4000 | USD-cent |
| R10 | A | CC_A | -6000 | VND |
| R10 | B | CC_B | -4001 | VND |

Floor ở R10 tạo (-6001,-4000), vẫn conservation -10001 và currency total không đổi, nhưng sai expected từng leg và phân bổ CC_A/CC_B. Lấy absolute tạo tổng +10001 thay −10001, nên conservation nguồn và currency total đều sai; full-row diff cũng sai. Không áp một dấu đảo thứ hai vào signed input.

### Đáp án 3

| Candidate độc lập | Count/currency total | Conservation theo cha | Group và T sai | Quyết định |
|---|---|---|---|---|
| (a) R01A=60100, R02D=−20100 | Vẫn 15; VND199999/USD7500 cent | R01=100100 và R02=−20100, cùng sai nguồn 100/−100 | Mọi group count/sum giữ nguyên; changed T=R01A,R02D | FAIL bởi conservation và full-row diff |
| (b) R01A=60100, R01B=39900 | Vẫn 15; VND199999/USD7500 cent | R01 vẫn 100000, đạt conservation | S4A/100/1000/VND/CC_A=34100 và CC_B=35899; changed T=R01A,R01B | FAIL bởi expected split/full-row và group |

Hai case chứng minh cả group và per-parent conservation đều không thay literal payload. Tại trường hợp đúng, cả ba lớp phải cùng đạt; không lấy (b) làm lý do bỏ conservation hoặc lấy (a) làm lý do bỏ kiểm group.

### Đáp án 4

| Candidate | Occurrence | distinctT | distinct parentK | Tiền so expected |
|---|---:|---:|---:|---|
| Bỏ R03D | 14 | 14 | 10 | Giữ nguyên |
| Thêm R03D một lần | 16 | 15 | 11 | Giữ nguyên |
| Thay K R03D | 15 | 15 | 11 | Giữ nguyên |

Ở case thay K, tập parent/T khác expected dù cardinality bằng nhau; rid/parentK association cũng sai. Cần occurrence và uniqueness, set diff, payload/lineage diff. Distinct count chỉ đếm số khóa khác nhau, không thấy multiplicity tăng ở khóa đã có.

### Đáp án 5

Ba tuple chung: S4A/100/1000/VND/CC_A, S4A/100/1000/VND/CC_B, S4A/100/1000/USD/CC_B. CellCC_A VND ởP1 có60000−20000=40000/2legs; ởP2 có−6000/1leg; gộp thành34000/3legs. `7+4−3=8`group tuple, không phải11.

Nếu cùng rid có mặt ở cảP1/P2, raw và emitted occurrence có thể bị đếm lặp. Phải kiểm manifest disjoint/full coverage trước khi cộng; không tự dedup chỉ vì amount giống nhau. Trong fixture hợp lệ, union của cả hai package có đúng16ID.

### Đáp án 6

R12/R14 FILTER_COMPANY, R13 FILTER_PERIOD, R15 REJECT ALLOCATION, R16 REJECT CURRENCY. Phương trình đúng là 16=3 FILTERED+13 selected; 13=11 ACCEPT+2 REJECT. Đổi riêng R16 thành filtered tạo nhãn giả 4 FILTERED/12 selected/11 ACCEPT/1 REJECT, nhưng candidate vẫn 15 T/VND199999/USD7500 cent. Nó chỉ che nghĩa vụ trong scope, không tạo lý do đã được chấp thuận. Default riêng R15 DIRECT_A sẽ thêm 1 leg/12345 VND, candidate 16 T/VND212344/USD7500 cent, với 12 ACCEPT/1 REJECT/3 FILTERED; đó vẫn là sai contract và disposition. Hai đề xuất là độc lập, không được gộp thành một cách làm v1 đạt. Toàn v1 giữ HOLD hai dòng chưa hợp lệ.

### Đáp án 7

Duplicate rid trả `DUPLICATE_RID`; key khuyết trả `SCHEMA_KEY`; complete=false trả `MANIFEST`; amount string trả `SCHEMA_AMOUNT`; actual parentK đổi tạo full-row/provenance diff. So input raw/header trước-sau, không chỉ total. Trong mã, mọi ca phải gọi đúng validator/comparator tương ứng; assertion về mã mong đợi bảo đảm không thất bại vì lỗi ngoài ý định. Không biến mã lab thành mã lỗi SAP.

### Đáp án 8

Một hồ sơ có thể viết như sau:

```text
Case COUNT-009-v1; chỉ logic fixture, chưa SAP runtime.
Scope company1000/2000, period202612; snapshot tổng hợp.
K=[source,client,company,year,document,item,ledger].
T=K+leg; group=source/client/company/currency/costCenter.
Raw16=FILTERED3+selected13; selected13=ACCEPT11+REJECT2.
R12/R14company, R13period; R15ALLOCATION/R16CURRENCY chưa xử lý.
Expected15T/11parentK; mỗiDIRECT1, SPLIT2, mọi payload khớp.
Accepted/target VND199999 và USD7500cent, không cộng chéo.
Report8cells; P1/P2 có7/4local cells và3tuple chung.
Offset/zero/duplicate/substituted key/package cases được kiểm.
PASS logic và accepted subset; HOLD toàn phạm vi vì hai REJECT.
Source completeness/quyền/metadata/release/runtime thật chưa xác minh.
```

Công việc runtime riêng cần đúng landscape/release, scope/quyền được phê duyệt và artifact chứng minh từng biên; PASS ở đây không tự cấp quyền chạy. Số dòng chỉ có ý nghĩa khi đi cùng grain và lời giải trình từng dòng, còn tổng tiền chỉ là một lớp kiểm chứ không phải kết luận cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng nhãn “records” trên hai artifact chưa đủ để lấy before trừ after?
2. Một parent có đủ hai leg và tổng leg đúng amount nguồn. Điều gì vẫn có thể sai?
3. Vì sao distinct count T không thay occurrence count, còn distinct parent count không thay tập parent K?
4. Có được dùng tỷ lệ accepted/raw làm chỉ số đầy đủ của nguồn SAP thật không?
5. Một Transformation dùng trạng thái phụ thuộc package. Kết quả đổi package size có nhất thiết bất biến như oracle bài này không?
6. Vì sao lọc company trước và period sau phải được ghi trong contract nếu R14 vi phạm cả hai?
7. Sau khi cả oracle, key diff và report group đều PASS, vì sao full scope và runtime vẫn chưa được xác nhận?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Cần cùng grain, scope, cut, trạng thái khả dụng và cách đếm occurrence/distinct. Hai số có thể lần lượt đếm ảnh nguồn và current, hoặc leg và ô tổng hợp, nên hiệu số trần chưa nói mất dữ liệu.
2. CostCenter, tỷ lệ từng leg, namespace, parentK/rid association hoặc period/currency vẫn có thể sai. Conservation chỉ chứng minh tổng theo cha; phải so đủ payload và lineage với expected độc lập.
3. Distinct T không thấy occurrence thừa của T đã có. Distinct parent count có thể bằng 11 khi một K thiếu được thay bằng K khác; cần uniqueness, tập khóa missing/extra và payload bên cạnh số lượng.
4. Không. Artifact raw16 là tập tổng hợp được cấp, không chứng minh extractor/phân quyền/source cut đã đủ. Ngay tỷ lệ accepted trên raw cũng trộn outside-scope với unresolved; phải công bố denominator và evidence riêng.
5. Không. Invariant ở đây dựa vào hàm xử lý từng cha không giữ trạng thái package. Routine/package grouping/runtime thực có điều kiện khác; phải kiểm thiết kế đúng release và artifact trong công việc được phép, không lấy lab thay bằng chứng đó.
6. Để disposition rời nhau và reason tái hiện được: R14 chỉ FILTER_COMPANY, không đếm thêm FILTER_PERIOD. Đổi thứ tự có thể đổi nhãn reason mà không đổi selected; contract và expected cần phát hiện thay đổi ấy.
7. R15/R16 vẫn trong scope nhưng chưa hợp lệ, nên full scope HOLD. Mọi PASS chỉ kiểm object tổng hợp; metadata, dữ liệu nguồn đầy đủ, quyền, active/Query và runtime SAP thật chưa được kiểm, không tự cấp quyền vận hành.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi COUNT-009-v1, snapshot tổng hợp, scope company1000/2000/period202612 và giới hạn completeness; không nhầm label monitor với grain lab.
- [ ] Manifest phủ chính xác R01–R16 một occurrence; thiếu/trùng/thay ID bị chặn trước khi biến đổi.
- [ ] Phân hoạch đúng 16=3 FILTERED+13 selected và 13=11 ACCEPT+2 REJECT; R14 có một reason, R15/R16 còn công khai.
- [ ] K đủ bảy chiều giữ primitive string và số không đầu; T thêm leg, report tuple bỏ document/item có chủ đích.
- [ ] Bốn SPLIT/bảy DIRECT tạo đúng 15 T/11 parent, multiplicity và tập leg của từng K khớp độc lập.
- [ ] Mọi T so đủ rid/parentK/K/leg/period/currency/costCenter/amount; missing/extra/changed/duplicate đều 0 ở ca đúng.
- [ ] Conservation từng cha và literal split cùng đạt; R10=-6000/-4001, không đổi signed input thành absolute hoặc floor âm.
- [ ] Zero R03D/R11D tồn tại; mất/trùng/thay zero bị bắt dù VND/USD có thể không đổi.
- [ ] Raw/selected/accepted/reject/target có số kiểm soát riêng; accepted/target/report giữ VND199999 và USD7500 cent, không cộng chéo currency.
- [ ] P1/P2 phủ không chồng raw; 7+4 local cells có 3 tuple giao thành 8, count/sum và contributor T cùng đúng.
- [ ] Offset trong cùng group, split sai, parent association sai, default R15 và schema/manifest lỗi đều có kết quả mong đợi; input bất biến trong oracle.
- [ ] Bàn giao tách PASS logic/tập accepted khỏi HOLD full scope và SAP/runtime/quyền chưa kiểm; evidence thật nếu có cần đúng audience/vòng đời, không có thao tác hoặc phát hành SAP.

## Tài liệu tham khảo

Các trang SAP dưới đây đã được mở và kiểm tra cho các khái niệm dùng trong bài. Chúng mô tả tình huống học tập và tùy chọn sản phẩm; cần đối chiếu release/runtime/metadata thực trước áp dụng. COUNT-009, chính sách3/5, expected và các số tiền đều là dữ liệu tổng hợp riêng, không trích từ tenant hay mô phỏng đầy đủ DTP. Không có tuyên bố đã chạy các bước vận hành trong tài liệu.

1. [SAP Learning — Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941): trách nhiệm Transformation/DTP và ví dụ giữ raw1:1; không phải quy tắc mọi tầng đều1:1.
2. [SAP Learning — Executing Data Transfer Processes and Exploring Master Data](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/executing-data-transfer-processes-and-exploring-master-data_d1833001-845f-4674-b94d-963b91ed62d0): request, bước xử lý và thông tin monitor.
3. [SAP Learning — Using Rule Groups](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-rule-groups_bf446d65-f7fc-4e4a-b2f1-060918a9ce82): vai trò các bộ quy tắc và ngữ nghĩa đích; fixture phân bổ trong bài là hợp đồng riêng.
4. [SAP Learning — Using Start Routine, End Routine and Expert Routine](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-start-routine-end-routine-and-expert-routine_b1998c3c-296e-4ac6-9276-0ea1046bad7e): package/source-target structures và thay đổi tập dòng; bài không triển khai routine.
5. [SAP Learning — Loading Data into the Data Warehouse Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-data-warehouse-layer_cf76d13e-4858-4d7e-a47f-500a69e96b86): ví dụ Standard aDSO, key có namespace và data activation.
6. [SAP Learning — Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731): runtime/package grouping; không coi count invariant trong bộ nhớ là kiểm chứng song song SAP.
7. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): rule type, aggregation và các chức năng có thể thay đổi grain theo thiết kế.
