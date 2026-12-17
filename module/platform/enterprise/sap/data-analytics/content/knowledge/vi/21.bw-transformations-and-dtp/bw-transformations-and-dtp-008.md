# Chạy DTP thử với bộ chứng từ đã biết kết quả

> **Trọng tâm bài học:** Thiết kế và kiểm chứng gói thử DTP có raw, baseline, expected và checkpoint độc lập để giải thích đúng từng chứng từ đi qua mỗi biên. **Nguyên tắc cốt lõi:** Tách candidate đúng, current mô hình đúng và toàn phạm vi còn lỗi; tổng tiền hoặc request thành công không thay thế bằng chứng đủ khóa, payload và quyền kiểm hệ thống thật.

## Mục tiêu học tập

- Đóng băng case/cut/mapping/reference/baseline và kiểm coverage của 16 raw ID trước đánh giá giá trị.
- Phân loại đủ ACCEPT, FILTERED, REJECT theo ID và giải thích vì sao ba dòng lỗi vẫn thuộc selection.
- Tính candidate mười K, current mười một K và sáu nhóm mà không nhầm overwrite với append hay suy delete.
- Phát hiện sai bù trừ, mất/trùng zero, thay K và sai department dù currency total không đổi.
- Đối chiếu artifact tại S2/S3 để phân biệt chưa có bằng chứng active với lỗi dữ liệu đã được chứng minh.
- Bàn giao kết luận PASS/FAIL/HOLD theo phạm vi, giữ unresolved và nêu rõ runtime, quyền cùng reporting SAP chưa kiểm.

## 1. Một phép thử có ích phải có khả năng kết luận sai

Một nhóm chuẩn bị báo cáo chi phí và muốn thử đường nạp từ dữ liệu nguồn đến aDSO. Người vận hành đưa ảnh chụp request thành công, người phân tích đưa một tổng tiền, còn người kiểm thử nói “đã nạp đủ”. Ba phát biểu ấy có thể nói về ba tập dữ liệu khác nhau. Request có thể chỉ nhận tập được chọn; Transformation có thể từ chối một phần; dữ liệu đã nhận có thể chưa ở trạng thái phục vụ báo cáo; và tổng đúng có thể che hai dòng sai bù trừ.

Bài thuộc chương **Biến đổi và DTP**, module **SAP Data Analytics**. Trọng tâm là chuẩn bị và kiểm một lần thử có đầu vào, kết quả chuẩn cùng ranh giới bằng chứng rõ ràng. Không dạy lại toàn bộ cách tạo Transformation hay chọn mô hình kho. Người học cần nối được từng quyết định của phép thử với một câu hỏi nghiệp vụ: đúng chứng từ, đúng công ty, đúng tiền tệ, đúng giá trị và đúng mốc dữ liệu nào?

Một bộ chứng từ “đã biết kết quả” không chỉ là tệp có vài dòng dễ cộng. Nó phải gồm cả dòng dương, âm, zero, trường hợp cùng số chứng từ khác namespace, dòng ngoài phạm vi, dòng bị từ chối và trạng thái đích trước thử. Kết quả chuẩn phải được xác định độc lập với chương trình đang được kiểm. Nếu lấy kết quả của chính Transformation làm expected, một lỗi được sao chép sang cả hai phía có thể mang nhãn PASS.

**Ranh giới thực hành:** toàn bộ hệ thống, chứng từ, request, packet và mốc dưới đây là giả lập. Bài chỉ xử lý mảng/object trong bộ nhớ; không kết nối SAP, không truy vấn bảng SAP, không chạy DTP, không nạp, sửa bộ lọc, activation, retry, thay quyền, triển khai hoặc phát hành. Các bước liên quan SAP được trình bày như yêu cầu đối với hồ sơ kiểm chứng trong một công việc được phép riêng, không phải chỉ thị thao tác hệ thống thật. Không có endpoint, tài khoản, bí mật hay lệnh vận hành SAP trong bài.

Đầu ra là **gói TEST-DTP-008-v1**: dữ liệu cố định, hợp đồng lựa chọn và biến đổi, snapshot đích ban đầu, expected từng biên, phép đối chiếu độc lập, kết luận PASS/FAIL/HOLD có phạm vi. PASS oracle chỉ chứng minh logic tổng hợp đã kê; không phải biên bản xác nhận một DTP hoặc một tenant SAP thật.

## 2. Chọn đúng đối tượng đang được thử

SAP mô tả Transformation là logic suy giá trị trường đích và DTP là định nghĩa cách, tập dữ liệu được chuyển. Vì vậy kiểm trường đích và kiểm tập được chuyển là hai việc liên quan nhưng không thay thế nhau. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3).

Với bài này, một phép thử được chia thành các biên logic:

| Biên | Artifact cần có | Câu hỏi được trả lời | Không tự chứng minh |
|---|---|---|---|
| Nguồn cố định | 16 raw ID, payload, manifest và SRC-CUT-08 | Đã nhận đúng bộ được cấp chưa? | Nguồn SAP thật đầy đủ |
| Lựa chọn | Lý do nhận/loại theo source, company, month | Có đưa nhầm hoặc bỏ nhầm phạm vi không? | Giá trị trường được đổi đúng |
| Biến đổi | Target candidate hoặc mã lỗi theo raw ID | Dấu, đơn vị tiền, department, K có đúng không? | Dữ liệu đã ghi xuống aDSO |
| Chờ cập nhật | Mười candidate cùng quan hệ với batch | Đang đề nghị cập nhật những K nào? | Active/reporting đã thay đổi |
| Trạng thái sau cập nhật giả lập | Snapshot 11 dòng từ baseline và candidate | Hiểu đúng overwrite và dòng không bị tác động chưa? | Activation hoặc Query SAP đã được kiểm |
| Bàn giao | Diff, kiểm soát, unresolved và giới hạn | Có đủ căn cứ kết luận trong phạm vi nào? | Có quyền phát hành kết quả thật |

Sơ đồ dưới đây mô tả các cổng của gói tổng hợp, không mô tả một DTP đã chạy. Nhánh HOLD không xóa các kết quả candidate/current đã kiểm; nó ngăn nâng kết luận đúng phần hợp lệ thành nghiệm thu đủ nguồn.

```mermaid
flowchart TD
    A["TEST-DTP-008-v1 và SRC-CUT-08"] --> B["Kiểm header và manifest 16 ID"]
    B --> C{"Packet phủ đúng tập ID?"}
    C -->|Không| D["FAIL input: chưa đánh giá target"]
    C -->|Có| E["Selection và MAP-08 với REF-08"]
    E --> F["3 FILTERED có lý do"]
    E --> G["3 REJECT giữ raw và reason"]
    E --> H["10 candidate cần đối chiếu toàn dòng"]
    H --> I{"K, payload và bucket khớp expected?"}
    I -->|Không| J["FAIL candidate và giữ diff"]
    I -->|Có| K["PASS candidate tại S2"]
    K --> L["Overwrite mô hình trên BASE-08"]
    L --> M["S3: 11 current, giữ BASE-Z"]
    G --> N["HOLD full scope; SAP chưa kiểm"]
    M --> N
    F --> N
```

Tài liệu SAP minh họa DTP có chế độ Full/Delta và filter trong một luồng cụ thể; thực thi thủ công khi thử cũng được phân biệt với tự động hóa sản xuất. Bài không sao chép thiết lập của luồng đó sang mọi nguồn. TEST-DTP-008-v1 dùng một **snapshot đầu vào tổng hợp**, không khởi tạo hoặc kiểm chứng trạng thái delta SAP. [SAP Learning: Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941).

### 2.1. Tách ba loại “chạy thử”

- **Kiểm logic ngoại tuyến:** chạy một hàm trên dữ liệu tổng hợp để kiểm hợp đồng và expected. Đây là việc duy nhất mã trong bài thực hiện.
- **Simulation/debug của SAP:** tính năng sản phẩm có điều kiện và tác động riêng theo release/runtime, không đồng nghĩa một hàm JavaScript. Không được ghi đã dùng tính năng đó khi chỉ chạy oracle.
- **Nạp thử trong môi trường được phép:** có khả năng tạo request và thay trạng thái lưu trữ, cần phạm vi, quyền, dữ liệu, đích và tiêu chí dừng được phê duyệt riêng. Bài không thực hiện.

Nếu một báo cáo thử không nói rõ thuộc loại nào, người nhận có thể hiểu sai rằng dữ liệu đã được ghi hoặc công cụ đã xác nhận runtime. Tên TEST hoặc LAB chỉ là nhãn, không tạo ra quyền thao tác. Một môi trường có ít dữ liệu vẫn có thể nối xuống đích khác hoặc chứa thông tin cần bảo vệ.

### 2.2. Không suy bảng active bằng số candidate

Ở cấu hình Standard DataStore Object được SAP mô tả, load và activation là các giai đoạn khác nhau; cách cập nhật key figure cũng phụ thuộc thiết kế. Điều đó giải thích vì sao cần snapshot trước/sau và bằng chứng đúng vùng, không chỉ count DTP. Bài chọn **overwrite trạng thái theo K** cho hàm thuần bộ nhớ; đây không phải xác nhận một aDSO thật đang cấu hình như vậy. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1).

Một tập candidate mười K có thể tạo active mười một K vì baseline đã có một K khác không được phép xóa. Full extraction không tự là lệnh xóa các dòng không xuất hiện. Nếu có Snapshot Support hoặc quy tắc thay thế toàn phạm vi, phải lập hợp đồng riêng với chứng cứ tập FULL đầy đủ, cùng filter/scope/cut. Tập thiếu partition hoặc còn reject không được dùng suy dòng vắng là bị xóa nghiệp vụ.

## 3. Đóng băng gói thử trước khi xem kết quả

Trong hồ sơ thực tế, “đóng băng” nghĩa là xác định đúng một phiên bản có thể nhận diện và giữ nguyên trong lúc so sánh, không phải tự sao chép mọi dữ liệu sản xuất để lưu vô hạn. Các giá trị sau là giả lập, không tham chiếu hệ thống hay người dùng thật:

| Thành phần | Giá trị của TEST-DTP-008-v1 | Lý do cần giữ |
|---|---|---|
| Case | TEST-DTP-008-v1 | Phân biệt thử lại cùng gói với thay hợp đồng |
| Input cut | SRC-CUT-08 | Không so expected của tập hôm qua với tập hôm nay |
| Mapping revision | MAP-08 | Chốt cách áp dấu và tra department |
| Reference revision | REF-08 | Không để department đổi theo lần tra sau |
| Baseline | BASE-08 | Biết đích trước thử có ba K nào |
| Model | OFFLINE_ONLY | Không nhầm với một request SAP thật |
| Selection | Source LAB_A/LAB_B, company 1000/2000, month 202612 | Chốt tập ứng viên theo câu hỏi báo cáo |
| Dạng giá trị | Snapshot current-item, RAW magnitude và D/C | Không cộng ảnh trạng thái như chênh lệch |
| Cập nhật logic | Overwrite theo K, không suy delete từ vắng mặt | Xác định snapshot cuối độc lập |
| Chính sách lỗi | Phân loại từng raw; giữ reject; full scope HOLD | Không giấu dòng lỗi trong nhãn kỹ thuật thành công |

Trong bài, header complete=true là **giả định được cấp của fixture**. Nó chỉ được chấp nhận khi đủ chính xác 16 raw ID theo manifest và hợp các packet phủ đúng tập đó, không thiếu hoặc giao chồng ID. Cờ ấy không chứng minh tính đầy đủ của nguồn SAP ngoài đời. Một nguồn có thể gửi cờ “xong” nhưng thiếu một công ty không nằm trong manifest đã kiểm; vấn đề đó cần bằng chứng nguồn độc lập, không được oracle nhỏ này giải quyết hộ.

Hợp đồng đặt thứ tự kiểm:

1. Nhận diện đúng case/cut/mapping/reference/baseline và model ngoại tuyến.
2. Kiểm danh tính raw, kiểu khóa và coverage của manifest/packet.
3. Lọc theo scope bằng các trường đã có kiểu hợp lệ.
4. Kiểm nội dung của các dòng trong scope, rồi tạo target hoặc reject.
5. Kiểm uniqueness của K accepted; không tự chọn dòng cuối nếu snapshot có hai dòng cùng K.
6. So candidate với literal độc lập, sau đó tính snapshot sau cập nhật giả lập từ baseline.
7. So snapshot, bucket và trạng thái unresolved; viết kết luận.

Thứ tự này là chính sách lab. Ví dụ R12 ngoài month không bị bắt phải thỏa mọi rule nội dung của target. Trong một triển khai thật, các loại lỗi có thể phát sinh trước/sau nơi filter chạy; cần xác minh thay vì coi thứ tự mã JavaScript là pipeline của SAP.

### 3.1. Chọn dữ liệu ít nhưng phân biệt được lỗi

Không cần nhiều triệu dòng để phát hiện việc bỏ source khỏi K hoặc áp dấu hai lần. Cần cặp chứng từ đủ giống để việc bỏ một trường gây hậu quả. Sau khi logic được kiểm bằng tập nhỏ, kiểm tải lớn mới trả lời câu hỏi khác: partition, đồng thời, thời gian, bộ nhớ và khôi phục. PASS mười dòng không chứng minh được độ trễ hoặc độ bền.

Các trường hợp có chủ đích trong fixture:

- R01 và R10 cùng document nhưng khác item, không được gộp.
- R01 và R07 cùng document/item nhưng khác company.
- R01 và R09 cùng document/item/company nhưng khác source.
- R02 và R06 mang dấu âm; R04 bằng zero vẫn là chứng từ.
- R14–R16 lần lượt sai miền tiền tệ, sai magnitude và thiếu reference.
- Ba baseline K có hai K được thay, một K không được tác động.
- R01 đổi cả amount lẫn department, nên chỉ kiểm currency total không đủ.
- Mười accepted được chia thành hai packet rồi chia lại; rule từng dòng phải không phụ thuộc số packet.

## 4. Grain, khóa, payload và đơn vị của fixture

**Grain nguồn được chọn:** một dòng trạng thái chứng từ ở SRC-CUT-08. **Grain candidate:** một dòng đã chuẩn hóa cho cùng danh tính. **Grain baseline/final:** một trạng thái hiện hành cho mỗi K. Không có delta event hoặc delete trong gói này.

Khóa logic có bảy thành phần, giữ đúng thứ tự:

```text
K = [source, client, company, year, document, item, ledger]
```

Tất cả thành phần là primitive string; client và item giữ số không đầu. Trong lab, year=2026, ledger=0L và client=100 cho mọi dòng hợp lệ. Đó là giới hạn gói thử, không phải định nghĩa mọi fiscal variant SAP. month là **tháng lịch YYYYMM trong fixture**, không được tự gọi là kỳ tài chính SAP. postingDay là ngày lịch YYYYMMDD và month phải khớp sáu ký tự đầu trên dòng accepted.

Payload target gồm month, postingDay, department, currency và signedMinor. Raw amountRaw là chuỗi số nguyên **không dấu** theo minor unit đã chốt: VND dùng đồng, USD dùng cent trong fixture. dc=D nhận dấu dương; dc=C nhận dấu âm. Không có quy đổi tiền tệ, tỷ giá hoặc dung sai. Ví dụ raw USD 2500 D tạo +2500 cent, không phải 2500 USD.

| Trường | Rule MAP-08 | Lỗi hoặc giới hạn |
|---|---|---|
| K | Giữ đủ bảy chuỗi; kiểm miền year/client/ledger của lab | RAW_SCHEMA cho cấu trúc; REJECT/SCOPE cho namespace ngoài hợp đồng |
| month | Giữ chuỗi sáu chữ số, selection 202612 | FILTER_MONTH trước kiểm nội dung target |
| postingDay | Ngày thực, month khớp tháng lịch | DATE |
| currency | Primitive string, chỉ VND hoặc USD | CURRENCY; không ép array thành chuỗi |
| amountRaw | Chuỗi từ 0 đến 1000000000, không dấu/decimal | MAGNITUDE; không parse một phần |
| dc | D hoặc C; áp dấu một lần | DC |
| costCenter | Chuỗi; tra đúng namespace và duy nhất | LOOKUP_NONE hoặc LOOKUP_MULTI |
| signedMinor | magnitude có dấu, số nguyên an toàn trong lab | Không phải kiểu vật lý SAP đã kiểm |
| ref | Giữ raw ID làm provenance | Không dùng ref thay K nghiệp vụ |

Trong mã, day là tên ngắn của postingDay và cc là tên ngắn của costCenter; chúng giữ đúng ý nghĩa đã kê trong hợp đồng. Ở baseline, ref=BASE-A/BASE-B/BASE-Z là nguồn gốc snapshot ban đầu. Khi overwrite K của A/B bằng candidate, ref thay theo raw R01/R02. K của Z giữ BASE-Z. Ref là bằng chứng của fixture; một hệ thống thật cần định nghĩa lineage có hỗ trợ và quyền xem phù hợp, không tạo raw ID giống ID SAP rồi gọi là đã thu thập.

## 5. Bộ chứng từ tổng hợp và expected độc lập

### 5.1. Reference REF-08

Mỗi dòng tra theo source/client/company/costCenter, không chỉ costCenter. REF-08 được coi cố định trong gói, không có tra cứu mạng và không mô phỏng dữ liệu chủ SAP. Gói này không có time-dependent reference; nếu thêm hiệu lực, phải sửa hợp đồng và expected riêng.

| source | client | company | costCenter | department |
|---|---|---|---|---|
| LAB_A | 100 | 1000 | CC10 | STORE |
| LAB_A | 100 | 1000 | CC20 | ONLINE |
| LAB_A | 100 | 1000 | CC30 | EXPORT |
| LAB_A | 100 | 2000 | CC10 | STORE |
| LAB_A | 100 | 2000 | CC30 | EXPORT |
| LAB_B | 100 | 1000 | CC10 | STORE |

### 5.2. Raw cố định

Các cột year=2026, client=100 và ledger=0L áp cho toàn bộ 16 dòng. postingDay mặc định 20261210, riêng R12 là 20261130. amountRaw giữ chuỗi đúng như bảng; -10 của R15 là lỗi có chủ ý chứ không phải một khoản credit hợp lệ. Khoản âm hợp lệ của lab được biểu diễn bằng magnitude dương và dc=C.

| ref | source | company | document | item | month | currency | amountRaw | dc | costCenter |
|---|---|---|---|---|---|---|---|---|---|
| R01 | LAB_A | 1000 | 8101 | 001 | 202612 | VND | 120000 | D | CC20 |
| R02 | LAB_A | 1000 | 8102 | 001 | 202612 | VND | 20000 | C | CC10 |
| R03 | LAB_A | 1000 | 8103 | 001 | 202612 | VND | 50000 | D | CC20 |
| R04 | LAB_A | 1000 | 8104 | 001 | 202612 | VND | 0 | D | CC20 |
| R05 | LAB_A | 1000 | 8105 | 001 | 202612 | USD | 2500 | D | CC30 |
| R06 | LAB_A | 1000 | 8106 | 001 | 202612 | USD | 500 | C | CC30 |
| R07 | LAB_A | 2000 | 8101 | 001 | 202612 | VND | 40000 | D | CC10 |
| R08 | LAB_A | 2000 | 8107 | 001 | 202612 | USD | 2000 | D | CC30 |
| R09 | LAB_B | 1000 | 8101 | 001 | 202612 | VND | 10000 | D | CC10 |
| R10 | LAB_A | 1000 | 8101 | 002 | 202612 | VND | 30000 | D | CC20 |
| R11 | LAB_A | 3000 | 8111 | 001 | 202612 | VND | 700000 | D | CC10 |
| R12 | LAB_A | 1000 | 8112 | 001 | 202611 | VND | 900000 | D | CC10 |
| R13 | LAB_C | 1000 | 8113 | 001 | 202612 | VND | 800000 | D | CC10 |
| R14 | LAB_A | 1000 | 8114 | 001 | 202612 | XXX | 100 | D | CC10 |
| R15 | LAB_A | 1000 | 8115 | 001 | 202612 | VND | -10 | D | CC10 |
| R16 | LAB_A | 1000 | 8116 | 001 | 202612 | VND | 6000 | D | CC99 |

Manifest là chính xác R01 đến R16. Packet P1 gồm R01,R02,R03,R04,R05,R11,R14,R16; packet P2 gồm R06,R07,R08,R09,R10,R12,R13,R15. Đây là tọa độ phân phối logic trong bài, không phải packet SAP hoặc thứ tự xử lý runtime. Cùng một raw ID không được xuất hiện ở hai packet; thay packet không làm thay danh tính nghiệp vụ.

### 5.3. Phân loại chuẩn

| Tập ref | Disposition | Lý do |
|---|---|---|
| R01–R10 | ACCEPT | Qua selection và MAP-08 |
| R11 | FILTERED | FILTER_COMPANY |
| R12 | FILTERED | FILTER_MONTH |
| R13 | FILTERED | FILTER_SOURCE |
| R14 | REJECT | CURRENCY |
| R15 | REJECT | MAGNITUDE |
| R16 | REJECT | LOOKUP_NONE |

Phương trình phải khớp cả ID và số lượng: **16=10 ACCEPT+3 FILTERED+3 REJECT**; trong selection có **13=10+3**. Không gọi ba dòng lỗi là “không thuộc phạm vi” chỉ vì chúng chưa tạo target. R16 là chứng từ trong scope thiếu reference; giảm selection để loại R16 sẽ đổi bài toán.

### 5.4. Mười target chuẩn

K được viết rút gọn source/company/document/item; ba phần client/year/ledger giữ 100/2026/0L như đã chốt. Tất cả target có month=202612 và postingDay=20261210.

| ref | source | company | document | item | department | currency | signedMinor |
|---|---|---|---|---|---|---|---:|
| R01 | LAB_A | 1000 | 8101 | 001 | ONLINE | VND | 120000 |
| R02 | LAB_A | 1000 | 8102 | 001 | STORE | VND | -20000 |
| R03 | LAB_A | 1000 | 8103 | 001 | ONLINE | VND | 50000 |
| R04 | LAB_A | 1000 | 8104 | 001 | ONLINE | VND | 0 |
| R05 | LAB_A | 1000 | 8105 | 001 | EXPORT | USD | 2500 |
| R06 | LAB_A | 1000 | 8106 | 001 | EXPORT | USD | -500 |
| R07 | LAB_A | 2000 | 8101 | 001 | STORE | VND | 40000 |
| R08 | LAB_A | 2000 | 8107 | 001 | EXPORT | USD | 2000 |
| R09 | LAB_B | 1000 | 8101 | 001 | STORE | VND | 10000 |
| R10 | LAB_A | 1000 | 8101 | 002 | ONLINE | VND | 30000 |

Đây là literal do bài xác định độc lập, không phải gọi transform(raw) để tạo expected. Khi sửa code xử lý, bảng chuẩn không được sửa chỉ để kết quả ứng viên qua kiểm. Nếu yêu cầu thật sự đổi, tạo hợp đồng và expected phiên bản khác, kèm lý do.

### 5.5. Baseline BASE-08 và current cuối

Baseline cũng dùng month=202612, postingDay=20261210. Z là dữ liệu không thuộc mười K accepted của gói nhưng đang có trong vùng đích logic; không có quyền xóa nó từ sự vắng mặt.

| ref | source | company | document | item | department | currency | signedMinor |
|---|---|---|---|---|---|---|---:|
| BASE-A | LAB_A | 1000 | 8101 | 001 | STORE | VND | 100000 |
| BASE-B | LAB_A | 1000 | 8102 | 001 | STORE | VND | -10000 |
| BASE-Z | LAB_A | 1000 | 8999 | 001 | STORE | VND | 9000 |

Current cuối đúng gồm nguyên mười target ở bảng 5.4 và BASE-Z không đổi. Hai K BASE-A/BASE-B được thay payload và ref bằng R01/R02; tám K khác được thêm. Vì vậy **3+10−2=11** current, không phải 13 hay 10. Đây là phép overwrite của mô hình bộ nhớ, không phải bằng chứng đã activation dữ liệu trong SAP.

## 6. Tự tính checkpoint và số kiểm soát

### 6.1. Tiền trước khi nhìn oracle

Tập candidate:

- VND=120000−20000+50000+0+40000+10000+30000=230000, trên bảy dòng.
- USD=2500−500+2000=4000 cent, trên ba dòng, tương đương 40,00 USD theo scale lab.
- Không cộng 230000 với 4000 thành một “tổng tiền”.

Baseline: VND=100000−10000+9000=99000, ba dòng. Current cuối: thêm BASE-Z vào tập candidate nên VND=239000 trên tám dòng, USD=4000 cent trên ba dòng.

Diễn giải khác: biến động VND từ baseline là +20000 cho A, −10000 cho B, +50000 cho C, +0 cho D, +40000 cho G, +10000 cho I và +30000 cho J, tổng +140000. 99000+140000=239000. USD ban đầu không có, cuối +4000 cent. Kiểm hai cách tính giúp phát hiện việc cộng candidate vào baseline mà không loại giá trị cũ của hai K được overwrite.

| Nhóm source/company/department/currency | Candidate count | Candidate sumMinor | Current count | Current sumMinor |
|---|---:|---:|---:|---:|
| LAB_A/1000/ONLINE/VND | 4 | 200000 | 4 | 200000 |
| LAB_A/1000/STORE/VND | 1 | -20000 | 2 | -11000 |
| LAB_A/1000/EXPORT/USD | 2 | 2000 | 2 | 2000 |
| LAB_A/2000/STORE/VND | 1 | 40000 | 1 | 40000 |
| LAB_A/2000/EXPORT/USD | 1 | 2000 | 1 | 2000 |
| LAB_B/1000/STORE/VND | 1 | 10000 | 1 | 10000 |

Nhóm STORE của LAB_A/1000 cuối gồm R02=−20000 và BASE-Z=9000. Baseline A trước đó là STORE100000 nhưng sau thử A chuyển ONLINE; không giữ thuộc tính cũ chỉ để tổng nhóm trông giống ban đầu.

### 6.2. Vector checkpoint

| Checkpoint | Raw đã giải trình | Candidate | Active logic | In-scope reject | Kết luận cho câu hỏi tương ứng |
|---|---:|---:|---:|---:|---|
| S0: gói đã đóng băng | 16 | Chưa tính | 3 baseline | Chưa đánh giá | Đủ fixture được cấp, chưa kiểm giá trị |
| S1: selection/disposition | 16 | 10 | 3 baseline | 3 | Candidate có thể được kiểm, full scope HOLD |
| S2: candidate toàn dòng đã khớp | 16 | 10 | 3 baseline | 3 | PASS candidate; không nói active đã đổi |
| S3: overwrite giả lập hoàn tất | 16 | 10 đã áp | 11 current | 3 | PASS current mô hình; full scope vẫn HOLD |

S2 có candidate đúng nhưng active còn 99000 VND, chưa có USD. Nếu ai đó đối chiếu active ở S2 với expected của S3, họ sẽ báo lỗi sai mốc. Ngược lại, việc current S3 đạt 239000 VND không giải quyết R14–R16. Không có dòng input nào được sửa tự động trong bài.

### 6.3. Phản chứng phải giữ trong gói thử

| Ứng viên sai độc lập | Count/tổng có thể thấy | Vì sao vẫn sai | Phép kiểm chỉ rõ |
|---|---|---|---|
| R01+100 và R03−100 | Candidate vẫn 10/VND230000/USD4000, mọi bucket vẫn bằng nhau | Hai payload cùng ONLINE bị sai bù trừ | Diff từng K/signedMinor |
| Bỏ R04 zero | Còn 9, tiền vẫn đúng | Thiếu một chứng từ hợp lệ | Missing K và count nhóm |
| Thêm bản sao R04 | Có 11, tiền vẫn đúng | Trùng occurrence của một K | Duplicate K, không chỉ Set size |
| Thay K R09 bằng document 8998 | Vẫn 10, tiền/nhóm có thể đúng | Mất một danh tính và thêm danh tính không có nguồn | Missing/extra K |
| Đổi department R01 về STORE | Currency total đúng | Sai phân bổ 120000 giữa hai department | Payload và bucket |
| Append baseline với candidate | 13 dòng, VND329000/USD4000 | Giữ cả ảnh cũ của A/B | Duplicate K và current expected |
| Xóa BASE-Z vì không có trong gói | Current 10/VND230000/USD4000 | Tự suy delete ngoài hợp đồng | Missing BASE-Z |
| Bỏ ba REJECT khỏi biên bản | Candidate vẫn đúng | Biến thiếu dữ liệu thành nghiệm thu đầy đủ | Disposition và unresolved gate |

Mỗi dòng là một ca độc lập, không cộng các lỗi lại thành một tình huống nếu đề không nói rõ. Một lỗi có thể làm tiền đúng, lỗi khác làm count đúng; bộ kiểm phải chỉ ra từng tiêu chí nào bị qua mặt thay vì chỉ ghi chung “số liệu không khớp”.

## 7. Oracle tự chứa, chỉ chạy trong bộ nhớ

Mã sau không dùng SAP SDK, mạng, filesystem, database hoặc child process. Nó chỉ dùng thư viện assert có sẵn của Node.js và dữ liệu literal trong mã. Không có thao tác tạo hay sửa DTP. Các nhãn lỗi đều của lab, không phải mã thông báo SAP.

Expected candidate, expected current, disposition và bucket được kê riêng. Các hàm xử lý không được gọi để tự sinh bản chuẩn. Hàm diff giữ multiplicity: một bản sao zero không biến mất chỉ vì dùng Map lấy dòng cuối. Mọi packet được kiểm coverage trước khi xử lý, và mô hình không suy delete khi raw thiếu K của baseline.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(test, label) { checks++; assert.ok(test, label); }
function eq(a, b, label) { checks++; assert.deepEqual(a, b, label); }
function must(code, f, label) {
  checks++;
  assert.throws(f, e => e && e.message === code, label);
}
const copy = x => structuredClone(x);
const stable = x => JSON.stringify(x);
const key = r => stable(r.k);
const rowSignature = r => stable([r.ref,r.k,r.month,r.day,r.department,
  r.currency,r.signedMinor]);
const str = x => typeof x === "string" && x.length > 0;
const dense = (a,n) => Array.isArray(a) && a.length === n &&
  Array.from({length:n},(_,i)=>i).every(i =>
    Object.prototype.hasOwnProperty.call(a,i) && str(a[i]));
const unique = a => new Set(a).size === a.length;
function fail(s) { throw new Error(s); }
const header = {
  caseId:"TEST-DTP-008-v1",cut:"SRC-CUT-08",mapping:"MAP-08",
  reference:"REF-08",baseline:"BASE-08",model:"OFFLINE_ONLY",
  complete:true,expectedIds:Array.from({length:16},(_,i)=>
    "R"+String(i+1).padStart(2,"0"))
};
const ref = [
  ["LAB_A","100","1000","CC10","STORE"],
  ["LAB_A","100","1000","CC20","ONLINE"],
  ["LAB_A","100","1000","CC30","EXPORT"],
  ["LAB_A","100","2000","CC10","STORE"],
  ["LAB_A","100","2000","CC30","EXPORT"],
  ["LAB_B","100","1000","CC10","STORE"]
];
const raw = [
  {id:"R01",k:["LAB_A","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"120000",dc:"D",cc:"CC20"},
  {id:"R02",k:["LAB_A","100","1000","2026","8102","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"20000",dc:"C",cc:"CC10"},
  {id:"R03",k:["LAB_A","100","1000","2026","8103","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"50000",dc:"D",cc:"CC20"},
  {id:"R04",k:["LAB_A","100","1000","2026","8104","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"0",dc:"D",cc:"CC20"},
  {id:"R05",k:["LAB_A","100","1000","2026","8105","001","0L"],month:"202612",day:"20261210",currency:"USD",amountRaw:"2500",dc:"D",cc:"CC30"},
  {id:"R06",k:["LAB_A","100","1000","2026","8106","001","0L"],month:"202612",day:"20261210",currency:"USD",amountRaw:"500",dc:"C",cc:"CC30"},
  {id:"R07",k:["LAB_A","100","2000","2026","8101","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"40000",dc:"D",cc:"CC10"},
  {id:"R08",k:["LAB_A","100","2000","2026","8107","001","0L"],month:"202612",day:"20261210",currency:"USD",amountRaw:"2000",dc:"D",cc:"CC30"},
  {id:"R09",k:["LAB_B","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"10000",dc:"D",cc:"CC10"},
  {id:"R10",k:["LAB_A","100","1000","2026","8101","002","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"30000",dc:"D",cc:"CC20"},
  {id:"R11",k:["LAB_A","100","3000","2026","8111","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"700000",dc:"D",cc:"CC10"},
  {id:"R12",k:["LAB_A","100","1000","2026","8112","001","0L"],month:"202611",day:"20261130",currency:"VND",amountRaw:"900000",dc:"D",cc:"CC10"},
  {id:"R13",k:["LAB_C","100","1000","2026","8113","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"800000",dc:"D",cc:"CC10"},
  {id:"R14",k:["LAB_A","100","1000","2026","8114","001","0L"],month:"202612",day:"20261210",currency:"XXX",amountRaw:"100",dc:"D",cc:"CC10"},
  {id:"R15",k:["LAB_A","100","1000","2026","8115","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"-10",dc:"D",cc:"CC10"},
  {id:"R16",k:["LAB_A","100","1000","2026","8116","001","0L"],month:"202612",day:"20261210",currency:"VND",amountRaw:"6000",dc:"D",cc:"CC99"}
];
const packets = [
  {id:"P1",ids:["R01","R02","R03","R04","R05","R11","R14","R16"]},
  {id:"P2",ids:["R06","R07","R08","R09","R10","R12","R13","R15"]}
];
const baseline = [
  {ref:"BASE-A",k:["LAB_A","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:100000},
  {ref:"BASE-B",k:["LAB_A","100","1000","2026","8102","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:-10000},
  {ref:"BASE-Z",k:["LAB_A","100","1000","2026","8999","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:9000}
];
const expected = [
  {ref:"R01",k:["LAB_A","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:120000},
  {ref:"R02",k:["LAB_A","100","1000","2026","8102","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:-20000},
  {ref:"R03",k:["LAB_A","100","1000","2026","8103","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:50000},
  {ref:"R04",k:["LAB_A","100","1000","2026","8104","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:0},
  {ref:"R05",k:["LAB_A","100","1000","2026","8105","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:2500},
  {ref:"R06",k:["LAB_A","100","1000","2026","8106","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:-500},
  {ref:"R07",k:["LAB_A","100","2000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:40000},
  {ref:"R08",k:["LAB_A","100","2000","2026","8107","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:2000},
  {ref:"R09",k:["LAB_B","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:10000},
  {ref:"R10",k:["LAB_A","100","1000","2026","8101","002","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:30000}
];
const expectedCurrent = [
  {ref:"R01",k:["LAB_A","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:120000},
  {ref:"R02",k:["LAB_A","100","1000","2026","8102","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:-20000},
  {ref:"R03",k:["LAB_A","100","1000","2026","8103","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:50000},
  {ref:"R04",k:["LAB_A","100","1000","2026","8104","001","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:0},
  {ref:"R05",k:["LAB_A","100","1000","2026","8105","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:2500},
  {ref:"R06",k:["LAB_A","100","1000","2026","8106","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:-500},
  {ref:"R07",k:["LAB_A","100","2000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:40000},
  {ref:"R08",k:["LAB_A","100","2000","2026","8107","001","0L"],month:"202612",day:"20261210",department:"EXPORT",currency:"USD",signedMinor:2000},
  {ref:"R09",k:["LAB_B","100","1000","2026","8101","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:10000},
  {ref:"R10",k:["LAB_A","100","1000","2026","8101","002","0L"],month:"202612",day:"20261210",department:"ONLINE",currency:"VND",signedMinor:30000},
  {ref:"BASE-Z",k:["LAB_A","100","1000","2026","8999","001","0L"],month:"202612",day:"20261210",department:"STORE",currency:"VND",signedMinor:9000}
];
const expectedDisposition = [
  ["R01","ACCEPT","OK"],["R02","ACCEPT","OK"],["R03","ACCEPT","OK"],
  ["R04","ACCEPT","OK"],["R05","ACCEPT","OK"],["R06","ACCEPT","OK"],
  ["R07","ACCEPT","OK"],["R08","ACCEPT","OK"],["R09","ACCEPT","OK"],
  ["R10","ACCEPT","OK"],["R11","FILTERED","FILTER_COMPANY"],
  ["R12","FILTERED","FILTER_MONTH"],["R13","FILTERED","FILTER_SOURCE"],
  ["R14","REJECT","CURRENCY"],["R15","REJECT","MAGNITUDE"],
  ["R16","REJECT","LOOKUP_NONE"]
];
function dayValid(s) {
  if (typeof s !== "string" || !/^\d{8}$/.test(s)) return false;
  const iso=s.slice(0,4)+"-"+s.slice(4,6)+"-"+s.slice(6,8);
  const date=new Date(iso+"T00:00:00.000Z");
  return !Number.isNaN(date.valueOf()) &&
    date.toISOString().slice(0,10)===iso;
}
function targetValid(r) {
  return r && dense(r.k,7) && str(r.ref) &&
    r.k[1]==="100" && r.k[3]==="2026" && r.k[6]==="0L" &&
    ["LAB_A","LAB_B"].includes(r.k[0]) &&
    ["1000","2000"].includes(r.k[2]) &&
    typeof r.month==="string" && r.month==="202612" &&
    dayValid(r.day) && r.day.slice(0,6)===r.month &&
    typeof r.currency==="string" && ["VND","USD"].includes(r.currency) &&
    typeof r.department==="string" &&
    ["STORE","ONLINE","EXPORT"].includes(r.department) &&
    Number.isSafeInteger(r.signedMinor);
}
function validateTargets(a) {
  if (!Array.isArray(a) || !a.every(targetValid)) fail("TARGET_SCHEMA");
  if (!unique(a.map(key))) fail("TARGET_DUPLICATE");
}
function checkEnvelope(h, a, ps, reference) {
  const fixed={caseId:"TEST-DTP-008-v1",cut:"SRC-CUT-08",
    mapping:"MAP-08",reference:"REF-08",baseline:"BASE-08",
    model:"OFFLINE_ONLY"};
  if (!h || Object.keys(fixed).some(k=>h[k]!==fixed[k]) ||
      h.complete!==true || !Array.isArray(h.expectedIds)) fail("HEADER");
  const ids=Array.from({length:16},(_,i)=>"R"+String(i+1).padStart(2,"0"));
  if (stable([...h.expectedIds].sort())!==stable(ids)) fail("MANIFEST");
  if (!Array.isArray(a) || !a.every(r=>r && str(r.id) &&
      dense(r.k,7) && typeof r.month==="string" && /^\d{6}$/.test(r.month)))
    fail("RAW_SCHEMA");
  if (!unique(a.map(r=>r.id))) fail("RAW_DUPLICATE_ID");
  if (stable(a.map(r=>r.id).sort())!==stable(ids)) fail("RAW_COVERAGE");
  if (!Array.isArray(ps) || !ps.every(p=>p && str(p.id) &&
      Array.isArray(p.ids) && p.ids.every(str)) ||
      !unique(ps.map(p=>p.id))) fail("PACKET_SCHEMA");
  const delivered=ps.flatMap(p=>p.ids);
  if (!unique(delivered) || stable([...delivered].sort())!==stable(ids))
    fail("PACKET_COVERAGE");
  if (!Array.isArray(reference) ||
      !reference.every(r=>dense(r,5))) fail("REFERENCE_SCHEMA");
}
function convert(r, reference) {
  const [s,client,company,year,doc,item,ledger]=r.k;
  if (!["LAB_A","LAB_B"].includes(s)) return ["FILTERED","FILTER_SOURCE"];
  if (!["1000","2000"].includes(company)) return ["FILTERED","FILTER_COMPANY"];
  if (r.month!=="202612") return ["FILTERED","FILTER_MONTH"];
  if (client!=="100" || year!=="2026" || ledger!=="0L")
    return ["REJECT","SCOPE"];
  if (!dayValid(r.day) || r.day.slice(0,6)!==r.month) return ["REJECT","DATE"];
  if (typeof r.currency!=="string" || !["VND","USD"].includes(r.currency))
    return ["REJECT","CURRENCY"];
  if (typeof r.amountRaw!=="string" || !/^(0|[1-9]\d*)$/.test(r.amountRaw) ||
      r.amountRaw.length>10 || Number(r.amountRaw)>1000000000)
    return ["REJECT","MAGNITUDE"];
  if (typeof r.dc!=="string" || !["D","C"].includes(r.dc)) return ["REJECT","DC"];
  if (!str(r.cc)) return ["REJECT","LOOKUP_NONE"];
  const m=reference.filter(x=>x[0]===s && x[1]===client &&
    x[2]===company && x[3]===r.cc);
  if (m.length!==1) return ["REJECT",m.length?"LOOKUP_MULTI":"LOOKUP_NONE"];
  const signedMinor=(r.dc==="D"?1:-1)*Number(r.amountRaw);
  return ["ACCEPT","OK",{ref:r.id,k:[s,client,company,year,doc,item,ledger],
    month:r.month,day:r.day,department:m[0][4],currency:r.currency,
    signedMinor:Object.is(signedMinor,-0)?0:signedMinor}];
}
function evaluate(h,a,ps,reference) {
  checkEnvelope(h,a,ps,reference);
  const byId=new Map(a.map(r=>[r.id,r]));
  const disposition=[],candidate=[];
  for (const p of ps) for (const id of p.ids) {
    const [state,reason,value]=convert(byId.get(id),reference);
    disposition.push([id,state,reason]);
    if (state==="ACCEPT") candidate.push(value);
  }
  validateTargets(candidate);
  return {disposition:disposition.sort((a,b)=>a[0].localeCompare(b[0])),
    candidate: candidate.sort((a,b)=>a.ref.localeCompare(b.ref)),
    fullScope:disposition.some(x=>x[1]==="REJECT")?"HOLD":"READY"};
}
function overwrite(before,candidate) {
  validateTargets(before); validateTargets(candidate);
  const m=new Map(before.map(r=>[key(r),copy(r)]));
  for (const r of candidate) m.set(key(r),copy(r));
  return [...m.values()];
}
const canonicalRows = a => [...a].sort((a,b)=>key(a).localeCompare(key(b)));
function diff(actual,wanted) {
  validateTargets(wanted);
  if (!Array.isArray(actual) || !actual.every(targetValid)) fail("TARGET_SCHEMA");
  const count=new Map(),first=new Map();
  for (const r of actual) {
    const k=key(r); count.set(k,(count.get(k)||0)+1);
    if (!first.has(k)) first.set(k,r);
  }
  const want=new Map(wanted.map(r=>[key(r),r]));
  return {
    missing:[...want.keys()].filter(k=>!first.has(k)).sort(),
    extra:[...first.keys()].filter(k=>!want.has(k)).sort(),
    duplicate:[...count].filter(x=>x[1]>1).map(x=>x[0]).sort(),
    changed:[...want].filter(([k,r])=>first.has(k) &&
      rowSignature(first.get(k))!==rowSignature(r)).map(x=>x[0]).sort()
  };
}
const clean={missing:[],extra:[],duplicate:[],changed:[]};
function buckets(a,mode) {
  const m={};
  for (const r of a) {
    const parts=mode==="currency"?[r.currency]:
      [r.k[0],r.k[2],r.department,r.currency];
    const k=parts.join("/");
    if (!m[k]) m[k]={count:0,sum:0};
    m[k].count++; m[k].sum+=r.signedMinor;
  }
  return Object.fromEntries(Object.entries(m).sort((a,b)=>a[0].localeCompare(b[0])));
}
const expectedBuckets = {
  "LAB_A/1000/EXPORT/USD":{count:2,sum:2000},
  "LAB_A/1000/ONLINE/VND":{count:4,sum:200000},
  "LAB_A/1000/STORE/VND":{count:1,sum:-20000},
  "LAB_A/2000/EXPORT/USD":{count:1,sum:2000},
  "LAB_A/2000/STORE/VND":{count:1,sum:40000},
  "LAB_B/1000/STORE/VND":{count:1,sum:10000}
};
const frozen=stable({header,raw,packets,ref,baseline,expected,expectedCurrent});
const result=evaluate(header,raw,packets,ref);
eq(result.disposition,expectedDisposition,"all disposition literals");
eq(result.candidate,expected,"all candidate literals");
eq(result.fullScope,"HOLD","rejects remain in scope");
eq(diff(result.candidate,expected),clean,"candidate full-row diff");
const reordered=expected.map(r=>Object.fromEntries(Object.entries(r).reverse()));
eq(diff(reordered,expected),clean,"object property order is not payload");
eq(buckets(result.candidate,"currency"),
  {USD:{count:3,sum:4000},VND:{count:7,sum:230000}},"candidate currency");
eq(buckets(result.candidate,"groups"),expectedBuckets,"six candidate groups");
eq(buckets(baseline,"currency"),{VND:{count:3,sum:99000}},"baseline");
const current=overwrite(baseline,result.candidate);
eq(current.length,11,"three plus ten minus two");
eq(diff(current,expectedCurrent),clean,"current full-row diff");
eq(buckets(current,"currency"),
  {USD:{count:3,sum:4000},VND:{count:8,sum:239000}},"current currency");
const cb=copy(expectedBuckets); cb["LAB_A/1000/STORE/VND"]={count:2,sum:-11000};
eq(buckets(current,"groups"),cb,"six current groups");
const repack=[
  {id:"Q1",ids:header.expectedIds.filter((_,i)=>i%3===0)},
  {id:"Q2",ids:header.expectedIds.filter((_,i)=>i%3===1)},
  {id:"Q3",ids:header.expectedIds.filter((_,i)=>i%3===2)}
];
eq(evaluate(header,[...raw].reverse(),repack,ref),result,"repartition not business change");
const twice=overwrite(current,result.candidate);
eq(canonicalRows(twice),canonicalRows(current),"same snapshot overwrite no amount growth");
eq(buckets(twice,"currency"),buckets(current,"currency"),"second currency control");
const missingZero=result.candidate.filter(r=>r.ref!=="R04");
eq(buckets(missingZero,"currency").VND.sum,230000,"missing zero keeps sum");
eq(diff(missingZero,expected).missing.length,1,"missing zero fails K");
const dupZero=[...copy(expected),copy(expected[3])];
eq(buckets(dupZero,"currency").VND.sum,230000,"duplicate zero keeps sum");
eq(diff(dupZero,expected).duplicate.length,1,"duplicate zero detected");
const offset=copy(expected); offset[0].signedMinor+=100; offset[2].signedMinor-=100;
eq(buckets(offset,"groups"),expectedBuckets,"offset keeps every group");
eq(diff(offset,expected).changed.length,2,"offset changes two payloads");
const replace=copy(expected); replace[8].k[4]="8998";
eq(buckets(replace,"currency"),buckets(expected,"currency"),"substitute K keeps totals");
eq(diff(replace,expected).missing.length,1,"substitute K missing");
eq(diff(replace,expected).extra.length,1,"substitute K extra");
const wrongGroup=copy(expected); wrongGroup[0].department="STORE";
eq(buckets(wrongGroup,"currency"),buckets(expected,"currency"),"wrong group keeps currency");
eq(diff(wrongGroup,expected).changed.length,1,"wrong group payload mismatch");
ok(stable(buckets(wrongGroup,"groups"))!==stable(expectedBuckets),"wrong bucket differs");
eq(diff([...copy(baseline),...copy(expected)],expectedCurrent).duplicate.length,2,
  "append old and new versions duplicates A B");
eq(buckets([...baseline,...expected],"currency").VND.sum,329000,"wrong append sum");
eq(diff(expected,expectedCurrent).missing.length,1,"BASE-Z must remain");
function badEnvelope(code,change,label) {
  const h=copy(header),a=copy(raw),ps=copy(packets),rf=copy(ref);
  change(h,a,ps,rf); const before=stable({h,a,ps,rf});
  must(code,()=>evaluate(h,a,ps,rf),label);
  eq(stable({h,a,ps,rf}),before,label+" inputs unchanged");
}
badEnvelope("HEADER",h=>{h.complete=false;},"incomplete header");
badEnvelope("HEADER",h=>{h.cut="SRC-CUT-09";},"wrong cut");
badEnvelope("HEADER",h=>{h.model="SAP_EXECUTED";},"cannot claim runtime");
badEnvelope("MANIFEST",h=>{h.expectedIds[15]="R17";},"manifest identity");
badEnvelope("RAW_COVERAGE",(_,a)=>{a.pop();},"missing raw");
badEnvelope("RAW_DUPLICATE_ID",(_,a)=>{a[15].id="R01";},"duplicate raw id");
badEnvelope("RAW_SCHEMA",(_,a)=>{delete a[0].k[3];},"sparse key");
badEnvelope("RAW_SCHEMA",(_,a)=>{a[0].k[5]=1;},"numeric item");
badEnvelope("PACKET_COVERAGE",(_,a,ps)=>{ps[1].ids.pop();},"missing packet line");
badEnvelope("PACKET_COVERAGE",(_,a,ps)=>{ps[1].ids.push("R01");},"overlap packet");
badEnvelope("PACKET_SCHEMA",(_,a,ps)=>{ps[1].id="P1";},"duplicate packet id");
function rowReject(i,change,code,label) {
  const a=copy(raw); change(a[i]); const before=stable(a);
  const out=evaluate(header,a,packets,ref);
  eq(out.disposition.find(x=>x[0]===a[i].id),
    [a[i].id,"REJECT",code],label);
  eq(stable(a),before,label+" raw unchanged");
}
rowReject(0,r=>{r.currency=["VND"];},"CURRENCY","array currency");
rowReject(0,r=>{r.amountRaw=120000;},"MAGNITUDE","numeric magnitude");
rowReject(0,r=>{r.amountRaw="12.5";},"MAGNITUDE","decimal not minor integer");
rowReject(0,r=>{r.amountRaw="1000000001";},"MAGNITUDE","lab bound");
rowReject(0,r=>{r.dc="X";},"DC","unknown sign");
rowReject(0,r=>{r.day="20261232";},"DATE","invalid date");
rowReject(0,r=>{r.day="20261110";},"DATE","day month mismatch");
rowReject(0,r=>{r.k[1]="200";},"SCOPE","wrong client not silently accepted");
const overlap=copy(ref); overlap.push(copy(ref[1]));
eq(evaluate(header,raw,packets,overlap).disposition[0],
  ["R01","REJECT","LOOKUP_MULTI"],"overlapping reference no first row fallback");
const badKey=copy(raw); badKey[9].k=copy(badKey[0].k);
must("TARGET_DUPLICATE",()=>evaluate(header,badKey,packets,ref),"duplicate accepted K");
const corruptBase=copy(baseline); corruptBase.push(copy(corruptBase[2]));
must("TARGET_DUPLICATE",()=>overwrite(corruptBase,expected),"duplicate baseline fails");
eq(stable({header,raw,packets,ref,baseline,expected,expectedCurrent}),frozen,
  "original fixture unchanged");
console.log("PASS",checks,"checks; 16=10+3+3; candidate10/current11;",
  "VND230000/239000 and USD4000 cent; full scope HOLD");
```

### 7.1. Cách đọc mã mà không suy quá phạm vi

Với literal giữ nguyên, oracle in ra 72 checks PASS: 16=10+3+3, candidate có 10 dòng, current có 11 dòng; VND lần lượt 230000/239000 và USD đều 4000 cent. Kết quả này là kiểm logic trong bộ nhớ, không phải kết quả DTP Monitor.

Hàm evaluate không có lệnh lưu. Nó trả candidate, disposition và fullScope. Hàm overwrite tạo Map trên bản sao baseline; chỉ thay trạng thái các K được cấp. Hai hàm tách biệt để S2 không bị gọi nhầm là S3. Cùng candidate áp lại cho ra cùng current trong mô hình này vì overwrite ảnh trạng thái, không phải vì SAP tự bảo đảm mọi tải lặp đều an toàn.

Hàm checkEnvelope kiểm ID và packet trước convert. Một packet thiếu R16 không được phép trở thành kết quả “không còn lỗi” chỉ vì dòng lỗi chưa đến. Một source ID lặp là lỗi gói; fixture không diễn giải nó như sự kiện replay có hợp đồng riêng. Thử delta hoặc additive cần bài kiểm khác, có event identity/sequence/semantics thích hợp.

Hàm diff không bỏ qua ref, month, ngày hoặc department chỉ vì tiền đúng. Với cùng K, đổi provenance cũng là khác payload evidence của lab. Ở hệ thống thật cần xác định trường nào là nghiệp vụ, trường nào là evidence và phép so nào áp cho từng nhóm; không bắt tọa độ request mỗi lần thử phải giống nhau nếu hợp đồng vận hành không yêu cầu.

Các guard primitive string và sparse array chỉ bảo vệ dữ liệu JavaScript tổng hợp. Chúng không phải tuyên bố lỗ hổng của SAP. Node.js Number được giữ trong bound nhỏ để phép cộng ở đây chính xác; không suy từ đó mọi DEC/CURR/QUAN, decimal scaling hoặc overflow vật lý đã được kiểm.

### 7.2. Phép thử chưa có trong oracle

- Không kiểm kết nối, source extractor, ODP, full/delta state hoặc tính đầy đủ nguồn thật.
- Không mô phỏng request status, RSPM/TSN, DTIS, error DTP hoặc hành vi rollback SAP.
- Không thực thi ABAP/HANA runtime, generated program, parallel package hoặc commit.
- Không chứng minh toàn bộ rule thực tế độc lập packet; oracle chỉ có rule từng dòng thuần.
- Không kiểm response time, đồng thời, crash recovery, retention hoặc khả năng xem dữ liệu thật.
- Không kiểm CompositeProvider, Query, quyền người xem hoặc các bộ lọc biến của báo cáo.
- Không biến complete=true thành chữ ký của nguồn, hoặc token/model label thành chấp thuận vận hành.

Tài liệu SAP nhấn mạnh ABAP và SAP HANA runtime có những khác biệt có thể dẫn đến kết quả khác. Một bộ expected nghiệp vụ giữ nguyên khi đánh giá hai runtime, nhưng phải có evidence riêng từ triển khai được phép để kết luận tương đương. Bài không chuyển mã sang ABAP/AMDP và không khẳng định kiểm bộ nhớ thay thế bước đó. [SAP Learning: Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731).

## 8. Dùng gói thử để đọc evidence DTP có trách nhiệm

Khi một người có thẩm quyền cung cấp artifact từ một thử nghiệm SAP riêng, phải đối chiếu danh tính artifact với case/cut/rule/source-target đã phê duyệt trước khi dùng số trong đó. Không tự tìm dữ liệu khác, chạy lại hay chỉnh cấu hình chỉ vì hồ sơ còn thiếu. “Cần thêm evidence” là một kết luận hợp lệ.

SAP có DTP Monitor trong Cockpit và các điểm điều hướng từ quản lý request. Trang Help dùng tham chiếu dưới đây được xác minh qua nội dung chỉ mục; giao diện/release thực cần đối chiếu riêng. Bài chỉ dùng nó để xác định **loại artifact monitor cần nhận**, không khẳng định đã mở hay thực thi monitor thật. [SAP Help: Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html).

### 8.1. Bảng evidence tối thiểu

| Câu hỏi | Evidence trong case ngoại tuyến | Evidence còn cần nếu kiểm SAP thật | Không thay thế bằng |
|---|---|---|---|
| Đang kiểm đúng biên? | Header case/cut/MAP-08 | Source/target/DTP/Transformation revision đúng phạm vi | Tên mô tả gần giống |
| Đã đủ đầu vào? | Manifest16 và packet coverage | Source snapshot/selection/complete evidence phù hợp | Một count tổng |
| Dòng bị loại ở đâu? | Disposition từng ID | Step/message/row provenance có hỗ trợ | Tổng reject không có ID |
| Candidate đúng chưa? | Literal10 và diff zero | Artifact đầu ra đúng biên/release/runtime | Query tổng hợp ở biên khác |
| Đích trước thử thế nào? | BASE-08 ba K | Snapshot baseline và chính sách giữ nguyên được phép | Giả định “đích chắc rỗng” |
| Active/reporting ở cut nào? | S2/S3 tách nhau | Trạng thái vùng/activation/cut thích hợp | Request load thành công |
| Lỗi còn lại là gì? | Ba REJECT có reason | Danh sách unresolved và người xử lý theo quy trình | Xóa lỗi khỏi biên bản |
| Ai được xem/thao tác? | Không có hệ thống thật | Quyền và phạm vi đã được phê duyệt | Có thể đọc dữ liệu qua một đường khác |

Với target Standard được minh họa trong tài liệu SAP, activation mới đưa thay đổi vào lớp dữ liệu phục vụ báo cáo. Vì vậy evidence từ luồng thử cần phân biệt thời điểm nhận và thời điểm khả dụng; bài không hứa mọi loại aDSO đều có cùng vòng đời. [SAP Learning: Loading Data into the Data Warehouse Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-data-warehouse-layer_cf76d13e-4858-4d7e-a47f-500a69e96b86).

### 8.2. Lỗi cần giữ đúng ngữ cảnh

Nếu nhận một artifact nói 13 dòng được chọn nhưng chỉ 10 target, đó chưa phải bằng chứng mất ba dòng ngoài ý muốn: R14–R16 đã reject theo hợp đồng. Tuy nhiên, câu “chỉ nạp 10 dòng nên PASS toàn nguồn” vẫn sai. Phân loại đúng một dòng lỗi không biến nghiệp vụ của dòng đó thành đã được đáp ứng.

Nếu artifact không có quyền hiển thị chi tiết R16, không dùng quyền rộng hơn hoặc sao chép dữ liệu ra ngoài để lấp chỗ thiếu. Có thể yêu cầu evidence đã được phép với định danh/giá trị tối thiểu cần thiết; khi chưa có thì HOLD phần kết luận phụ thuộc nó. Nhu cầu kiểm chứng không tự tạo quyền đọc.

Nếu request kỹ thuật dừng trước khi candidate hoàn chỉnh, không lấy mười target literal làm kết quả đã xảy ra. Expected là điều phải kiểm, không phải log. Nếu request bị thử lại với revision khác hoặc nguồn đã đổi, lập cầu nối phiên bản trước khi so với TEST-DTP-008-v1.

### 8.3. Đừng biến gói known-answer thành bài đo hiệu năng

Mười candidate cố ý nhỏ để từng dòng kiểm tay được. Chia lại ba packet trong oracle chỉ chứng minh rule thuần của fixture không phụ thuộc đóng gói. Nó không chứng minh xử lý song song trên SAP, kích thước package tối ưu hoặc không có trạng thái chia sẻ trong routine.

Một nhu cầu hiệu năng thực cần các chỉ tiêu riêng: phạm vi dữ liệu, số dòng/byte, phân bố khóa, skew, runtime/release, điều kiện tải và phép đo có thể tái lập. Không lấy thời gian chạy Node.js vài mili giây làm thời gian dự kiến của DTP. Không tự tăng dữ liệu hoặc bật tùy chọn để thử khi chưa thuộc công việc được phép.

## 9. Sản phẩm mẫu: hồ sơ kiểm chứng đầu-cuối TEST-DTP-008-v1

Nhóm nhận đúng bộ raw ở mục 5.2, reference REF-08 và baseline BASE-08. Nhiệm vụ là đánh giá gói known-answer ngoại tuyến trước khi có một công việc kiểm SAP riêng; không phải làm sạch mọi input cho đến khi bảng kết quả xanh. Chủ thể giả lập phụ trách kiểm logic lập hồ sơ dưới đây để người khác tái tính từ bảng nguồn, không phải để thay chữ ký nghiệm thu vận hành.

Một biên bản cho case ban đầu chốt các lớp quyết định khác nhau:

```text
TEST-DTP-008-v1 / SRC-CUT-08 / MAP-08 / REF-08 / BASE-08.
INPUT_FIXTURE: 16 ID được phủ đúng; 10 ACCEPT, 3 FILTERED, 3 REJECT.
CANDIDATE_LOGIC: PASS, 10 K/payload; VND230000, USD4000 cent.
CURRENT_MODEL: PASS, 11 K; VND239000, USD4000 cent; BASE-Z giữ nguyên.
FULL_SCOPE: HOLD, R14 CURRENCY, R15 MAGNITUDE, R16 LOOKUP_NONE.
SAP_RUNTIME/AUTHORIZATION/REPORTING: NOT_EXECUTED, không có bằng chứng vận hành.
```

Đây không phải tự mâu thuẫn. Candidate PASS là kết luận về đúng mười dòng hợp lệ đã định nghĩa. Full scope HOLD là kết luận về 13 dòng trong selection, trong đó ba dòng chưa tạo target. Current model PASS là kết luận về một mô hình overwrite ngoại tuyến. Không kết luận nào trong ba câu tự xác nhận tải SAP thật.

### 9.1. Hồ sơ đã điền và tiêu chí kiểm lại

| Thành phần bàn giao | Nội dung đã chốt | Bằng chứng và ranh giới |
|---|---|---|
| Nhận dạng | TEST-DTP-008-v1 / SRC-CUT-08 / MAP-08 / REF-08 / BASE-08; OFFLINE_ONLY | Header chỉ nhận đúng phiên bản; không dùng tên request SAP bịa |
| Grain và K | Current-item; K gồm source/client/company/year/document/item/ledger | R01 khác R07 theo company, R09 theo source, R10 theo item; mã giữ chuỗi |
| Coverage | Đúng R01–R16; P1/P2 phủ không chồng; repartition Q1/Q2/Q3 cùng kết quả | Manifest và tập ID cùng khớp, không chỉ tổng 16 |
| Disposition | ACCEPT R01–R10; FILTERED R11/R12/R13; REJECT R14/R15/R16 | Toàn tập 16=10+3+3; trong scope 13=10+3; từng reason khớp mục 5.3 |
| Candidate S2 | 10 K/payload đúng bảng 5.4; VND 7 dòng/230000, USD 3 dòng/4000 cent | Missing/extra/duplicate/changed đều rỗng; sáu bucket candidate đúng mục 6.1 |
| Current S3 | 11 K: mười candidate và BASE-Z; VND 8 dòng/239000, USD 3 dòng/4000 cent | A/B overwrite; BASE-Z giữ ref/payload; sáu bucket current đúng mục 6.1 |
| Phản chứng | Offset R01/R03, mất/trùng R04 zero, thay K R09, department sai và append baseline | Không nghiệm thu vì chỉ tổng đúng; giữ loại diff và ID/K cụ thể |
| Phần chưa xong | R14 CURRENCY; R15 MAGNITUDE; R16 LOOKUP_NONE | Giữ raw v1 và full scope HOLD; không tự đổi currency, lấy trị tuyệt đối hay gán department |
| Phạm vi kết luận | PASS candidate và current mô hình; HOLD full scope | SAP load/activation/Query/runtime/quyền/hiệu năng NOT_EXECUTED; không có quyết định phát hành |

Năm lý do thiết kế cần bảo vệ khi bàn giao:

1. **Đóng băng cả baseline lẫn expected.** Nếu giả định đích rỗng, người kiểm dễ nhận mười dòng làm current đúng và bỏ BASE-Z. BASE-08 cho phép chứng minh cụ thể vì sao current là 11 và VND 239000, không chỉ một tổng có vẻ hợp lý.
2. **Tách biên candidate khỏi current.** S2 vẫn có ba baseline K; S3 mới là kết quả overwrite mô hình. Một artifact đúng nhưng khác checkpoint không được dùng làm bằng chứng mất dữ liệu hoặc thành công ở biên sau.
3. **Giữ disposition theo danh tính.** Count 13 in-scope và 10 accepted chỉ hữu ích khi R14–R16 có reason. Thiếu packet chứa R16 là lỗi coverage, không phải giải quyết được master thiếu.
4. **So toàn K/payload trước bucket.** Offset R01/R03 cùng ONLINE qua được tất cả bucket; thay K R09 cũng giữ tiền và phân bổ. Full-row diff chỉ ra hai kiểu sai khác nhau, còn currency/bucket giúp giải thích ảnh hưởng.
5. **Không nhập bằng chứng logic với bằng chứng vận hành.** Repartition và overwrite lặp chỉ xác nhận hàm thuần theo fixture. Muốn kết luận về ABAP/HANA, activation, quyền hoặc reporting phải có công việc và artifact riêng, không đổi nhãn OFFLINE_ONLY thành đã chạy SAP.

Ba nhánh ngoại lệ của hồ sơ: packet thiếu R16 khiến cổng input FAIL trước đánh giá; candidate mất R04 khiến candidate FAIL dù VND vẫn 230000; evidence active chưa có hoặc khác cut khiến current HOLD dù candidate đã PASS. Cả ba giữ nguyên expected v1 và không biến thành chỉ thị chạy lại, xóa, activation hoặc xin quyền rộng hơn.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ header v1 và chính xác R01–R16 | Kiểm coverage P1/P2 rồi phân loại | 16=10 ACCEPT+3 FILTERED+3 REJECT; từng ID/reason đúng mục 5.3, không che R16 |
| AC2 | Mười candidate từ MAP-08 | So K, multiplicity và mọi payload với literal | Mười K duy nhất, R04 zero còn, namespace và dấu đúng; bốn tập diff rỗng |
| AC3 | Candidate đã khớp tại S2 nhưng chưa có evidence biên sau | Viết kết luận checkpoint | PASS candidate; active mô hình vẫn BASE-08 ba K/99000 VND; không ghi SAP đã nạp hoặc activation |
| AC4 | BASE-08 và đủ mười candidate chuẩn | Áp overwrite trong bộ nhớ rồi so S3 | 3+10−2=11 K; BASE-Z giữ nguyên, VND239000/USD4000 cent và sáu nhóm khớp |
| AC5 | Candidate R01+100/R03−100 hoặc K R09 đổi document | Kiểm candidate với expected không đổi | Ca offset changed=2; ca thay K missing=1/extra=1; cả hai FAIL dù bucket không đổi |
| AC6 | Logic candidate/current PASS nhưng R14–R16 chưa xử lý | Bàn giao TEST-DTP-008-v1 | Full scope HOLD; giữ raw/reason, SAP/runtime/quyền/reporting NOT_EXECUTED; không tự phát hành |

### 9.2. Khi nào FAIL, khi nào HOLD?

| Tình trạng | Phán quyết phù hợp | Lý do |
|---|---|---|
| Candidate khác literal ở amount/K/department | FAIL candidate | Có bằng chứng cụ thể sai kết quả |
| Packet thiếu một raw ID | FAIL gói input | Không đáp ứng manifest đã chốt; không đánh giá như đủ input |
| Header chỉ cut khác | HOLD so sánh v1 hoặc FAIL nhận dạng gói | Cần xác minh có phải thử nghiệm khác; không trộn evidence |
| Candidate đúng nhưng không có artifact active | PASS candidate, HOLD active | Chưa có bằng chứng ở biên sau |
| Active model đúng nhưng còn ba reject | PASS mô hình, HOLD đầy đủ nguồn | Đúng phần hợp lệ không làm phần lỗi biến mất |
| Chưa có release/runtime/quyền thật | NOT_EXECUTED/CHƯA XÁC MINH | Không có phép thử đủ phạm vi ấy |
| Source yêu cầu changed contract có kiểm soát | Hồ sơ v2 đang chờ | Không tự sửa expected v1 để khớp kết quả |

Với fixture, lỗi input/header khiến oracle dừng chứ không “cố cứu” bằng cách bỏ dòng. Với hồ sơ từ hệ thống thật, người rà soát giữ evidence và nêu blocker; không biến phán quyết FAIL thành chỉ thị retry/delete. Sửa dữ liệu, sửa reference, thay filter hay nạp lại là những hành động khác cần quyền và phạm vi riêng.

### 9.3. Handoff cho người xử lý phần còn lại

R14 cần làm rõ currency đúng từ bằng chứng nguồn, không gán VND vì đa số dòng là VND. R15 cần phân biệt dữ liệu đã có dấu với hợp đồng magnitude+D/C; không lấy trị tuyệt đối rồi áp dấu khi chưa có bằng chứng. R16 cần reference hoặc chính sách missing-master được phê duyệt, không gán STORE theo một costCenter khác.

Gói bàn giao cần giữ raw gốc, ID lỗi, rule revision, reason và expected thay đổi được duyệt nếu có. Không sửa raw v1 để khiến lịch sử trông như từ đầu không lỗi. Quyền xử lý DTP và quyền xem báo cáo cũng không phải cùng câu hỏi; tài liệu SAP phân biệt standard authorizations cho hành động với analysis authorizations. [SAP Learning: Maintaining Standard Authorizations](https://learning.sap.com/courses/implementing-authorizations-in-sap-bw-4hana/maintaining-standard-authorizations_b98b2b60-ef18-49fb-9c0c-665e11f6f3a0).

Giới hạn retention cần được ghi theo chính sách đã phê duyệt khi có dữ liệu thật. Không mặc định giữ raw và log vô hạn chỉ vì useful cho test; cũng không xóa evidence còn cần để giải trình. Trong bài chỉ có literal tổng hợp và không thực hiện hành động vòng đời.

## Lỗi thường gặp và cách sửa

1. **Tạo expected từ chính hàm đang thử.** Khi rule dấu sai ở cả hai phía, phép so có thể vẫn PASS. Sửa hồ sơ bằng literal và tính tay độc lập; giữ rõ provenance của bản chuẩn.
2. **Chỉ có dữ liệu dương, cùng công ty, cùng source.** Thiếu cặp va chạm nên bỏ source/item khỏi K vẫn không lộ. Thêm cặp cần thiết vào thiết kế dữ liệu tổng hợp, không tự mở rộng dữ liệu thật.
3. **Chỉ kiểm tổng tiền.** Offset R01/R03 cùng nhóm không làm đổi count hoặc bucket. So full K/payload và giữ các ca sai có tổng không đổi.
4. **Xóa zero khỏi cả actual và expected.** Che được R04 mất dù nó là chứng từ hợp lệ. Kiểm presence và multiplicity trước lượng tiền.
5. **Đếm candidate như active cuối.** Candidate10 không bằng current11, cũng không phải active3 ở S2. Mỗi số phải đi cùng checkpoint và vùng logic.
6. **Append ảnh trạng thái vào baseline.** Giữ cả giá trị cũ của A/B thành VND 329000 thay 239000. Kiểm hợp đồng cập nhật và duplicate K; không chốt cách cộng từ tên DTP Full.
7. **Coi mọi vắng mặt là delete.** BASE-Z bị bỏ dù không có sự kiện xóa và gói còn reject. Giữ baseline ngoài tập tác động; nếu yêu cầu snapshot replacement thì lập hợp đồng khác.
8. **Dùng request thành công làm chứng nhận đầy đủ.** Không giải trình R14–R16 hoặc scope thật. Giữ ba cổng kỹ thuật/candidate/full scope riêng.
9. **Đổi packet hoặc runtime mà không giữ expected.** Không biết kết quả thay vì logic hay gói dữ liệu đã đổi. Gắn case/cut/revision và đối chiếu từng biên; runtime thật cần evidence riêng.
10. **Dùng một nhãn LAB để suy quyền.** Đề bài kỹ thuật không tự cho phép truy cập/nạp/xóa. Giữ công việc ngoại tuyến và yêu cầu rõ phạm vi cho kiểm hệ thống thật.

## Bài thực hành

### Bài 1. Tự phân hoạch mười sáu raw

Đầu vào là bảng 5.2, selection và MAP-08. Chưa nhìn đoạn expectedDisposition trong mã, hãy liệt kê ID accepted, filtered, rejected và reason. Ghi hai phương trình cho toàn bộ 16 dòng và cho tập trong selection. Nêu vì sao R16 không được chuyển sang FILTERED.

Đầu ra: một bảng disposition đủ 16 ID và một kết luận phạm vi tối đa ba câu. Không yêu cầu sửa nguồn hay tạo dữ liệu mới.

### Bài 2. Đối chiếu tiền và nhóm

Từ bảng target 5.4, tự tính currency count/sum và sáu nhóm source/company/department/currency. Sau đó dùng baseline ở mục 5.5 để tính current cuối bằng hai cách: overwrite theo từng K và baseline cộng biến động. Giải thích riêng chuyển STORE→ONLINE của A.

Đầu ra: hai bucket tiền, sáu nhóm, công thức 3+10−2 và số tiền current. Không cộng VND với USD-cent.

### Bài 3. Phát hiện hai lỗi mà bucket không bắt được

Ca A tăng R01 thêm 100 và giảm R03 đi 100. Ca B thay document của R09 từ 8101 thành 8998 nhưng giữ các trường khác. Hai ca độc lập. Với mỗi ca, cho biết count, currency total và sáu bucket có thay đổi không; chỉ rõ số K missing/extra/changed/duplicate theo phép so của lab.

Đầu ra: bảng hai ca và phán quyết candidate. Không sửa expected để làm ca sai thành PASS.

### Bài 4. Chọn đúng checkpoint

Một người cung cấp evidence S2 có candidate10 và active3/VND99000. Người khác đưa expected current11/VND239000/USD4000cent rồi kết luận “nạp bị thiếu”. Hãy viết phản hồi phân biệt điều đã chứng minh, điều chưa chứng minh và artifact cần nhận thêm.

Đầu ra: phản hồi tối đa tám dòng. Không đề nghị chạy activation hoặc retry thật; chỉ nêu evidence thiếu và trạng thái kết luận.

### Bài 5. Kiểm packet và dấu

Lần lượt xét các biến thể độc lập: bỏ R16 khỏi P1; P2 nhận thêm R01; R01.currency là array chứa VND; R01.day=20261232; R01.dc=X; header.complete=false. Dự đoán loại lỗi hoặc disposition trước khi đọc mã. Vì sao không thể gọi biến thể đầu là “không còn reject R16”?

Đầu ra: sáu kết quả mong đợi và điều kiện bất biến của input. Phân biệt lỗi gói chặn toàn bộ với dòng bị reject trong gói đủ manifest.

### Bài 6. Đánh giá hai lối cập nhật sai

Ca A append cả baseline3 với candidate10. Ca B chỉ giữ candidate10 làm current rồi bỏ BASE-Z. Tính row count, tổng VND/USD, duplicate/missing K trong từng ca. Một người nói cứ Full thì có quyền làm ca B; hãy phản bác bằng hợp đồng và điều kiện còn thiếu.

Đầu ra: bảng hai ca và một đoạn quyết định. Không hướng dẫn delete hoặc rollback hệ thống.

### Bài 7. Thiết kế một negative test bổ sung

Chọn một trường đã đặc tả nhưng chưa dùng trong ví dụ offset: ref, month, postingDay hoặc department. Tạo một candidate sai vẫn có count/currency total đúng. Nêu expected diff, artifact giúp định vị rule sai và giới hạn của phép thử.

Đầu ra: một thay đổi cụ thể trên bản sao candidate, kết quả mong đợi và cách chứng minh bản chuẩn không bị sửa. Không ghi thêm vào file hay gọi SAP.

### Bài 8. Viết biên bản known-answer không thổi phồng

Dùng case ban đầu viết biên bản tối đa 12 dòng. Phải có case/cut/revision, manifest/disposition, expected candidate/current, baseline không bị xóa, lỗi còn lại, loại phép thử, phần SAP chưa kiểm và quyết định full scope.

Đầu ra: một artifact đủ để người khác kiểm lại phạm vi. Không được viết “DTP SAP đã chạy thành công”, “đã activation”, “đã cấp quyền” hoặc “sẵn sàng publish”.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và giải thích cho tám bài thực hành</summary>

### Gợi ý bài 1

R01–R10 ACCEPT. R11 FILTER_COMPANY, R12 FILTER_MONTH, R13 FILTER_SOURCE. R14 CURRENCY, R15 MAGNITUDE, R16 LOOKUP_NONE đều REJECT. Toàn tập16=10+3+3; trong selection13=10+3. R16 có đúng source/company/month nên vẫn thuộc câu hỏi báo cáo; thiếu reference là lỗi xử lý, không phải bằng chứng nó ngoài scope. Candidate có thể PASS nhưng full scope còn HOLD ba dòng.

### Gợi ý bài 2

Candidate VND7/230000 và USD3/4000cent. Sáu nhóm lần lượt ONLINE4/200000VND, STORE1/−20000VND, EXPORT2/2000USDcent cho LAB_A/1000; STORE1/40000VND và EXPORT1/2000USDcent cho LAB_A/2000; STORE1/10000VND cho LAB_B/1000. Danh tính nhóm đầy đủ phải giữ source/company/currency như bảng, không chỉ tên department.

Baseline3 với A/B trùng hai K candidate nên3+10−2=11. Current=10candidate+BASE-Z; VND8/239000, USD3/4000. Từ baselineVND99000, net+140000 cho239000. A loại STORE100000 và nhận ONLINE120000; B thay−10000 bằng−20000, nên không dùng +120000−20000 như chênh lệch của cả hai mà quên số cũ.

### Gợi ý bài 3

Ca A vẫn10/VND230000/USD4000cent và mọi bucket giữ nguyên, nhưng changed=2, missing=extra=duplicate=0. Ca B vẫn count và mọi bucket, nhưng missing=1/extra=1, changed=duplicate=0 trên phần K chung. Ca A sai payload của danh tính có mặt; ca B thay danh tính. Cả hai FAIL candidate.

### Gợi ý bài 4

S2 đã có mười candidate nhưng active còn BASE-08 ba dòng là trạng thái được định nghĩa của checkpoint ấy. Không thể từ đó kết luận update đã làm mất dữ liệu hoặc đã hoàn tất. Candidate đúng cần diff với expected10; active sau cập nhật cần artifact đúng biên/cut tương ứng S3 và quan hệ với baseline/candidate. Tạm PASS candidate nếu evidence đủ, HOLD current; không tự chạy bước tiếp theo. Ba reject vẫn chưa được giải quyết dù sau đó có evidence active đúng.

### Gợi ý bài 5

Bỏ R16 khỏi P1 hoặc overlap R01 vào P2 đều PACKET_COVERAGE; currency array là REJECT/CURRENCY của R01; ngày20261232 là REJECT/DATE; dcX là REJECT/DC; complete=false là HEADER chặn gói. Mọi bản input phải giữ nguyên sau đánh giá. R16 vốn nằm trong P1; loại nó vi phạm manifest, không phải một phương pháp xử lý reject. Lỗi coverage dừng trước transform, khác một dòng hợp lệ về cấu trúc bị từ chối theo nội dung.

### Gợi ý bài 6

| Ca độc lập | Dòng | VND | USD-cent | Duplicate K | Missing K |
|---|---:|---:|---:|---:|---:|
| A: append baseline và candidate | 13 | 329000 | 4000 | 2, A/B | 0 |
| B: bỏ BASE-Z khỏi current | 10 | 230000 | 4000 | 0 | 1, BASE-Z |

Full extraction mô tả tập được đọc, không tự chỉ định xóa toàn bộ current. Gói này chọn overwrite không suy delete; còn reject, không có bằng chứng complete same-scope replacement hoặc quyền hành động. Không nghiệm thu hai ứng viên sai và không biến phán quyết thành chỉ thị thao tác SAP.

### Gợi ý bài 7

Ví dụ đổi department R01 từ ONLINE thành STORE giữ10 dòng/VND230000/USD4000cent. Diff changed=1; ONLINE thiếu120000 và STORE thừa120000. Giữ raw R01/REF-08/MAP-08 và expected để định vị lookup hoặc projection; không có evidence cho rằng SAP thật đã mắc lỗi ấy. Nếu đổi ref R01 thành R99, diff của lab cũng changed=1 dù tiền/department đúng, vì provenance là trường so trong artifact này. Chỉ thực hiện trên bản sao; fingerprint của literal nguồn/expected phải giữ nguyên.

### Gợi ý bài 8

```text
Case TEST-DTP-008-v1; model OFFLINE_ONLY.
SRC-CUT-08 / MAP-08 / REF-08 / BASE-08.
Input16 ID, packet coverage đúng, input không bị sửa.
Disposition10 ACCEPT/3 FILTERED/3 REJECT; in-scope13=10+3.
Candidate10 K/payload khớp literal; zero R04 và namespace giữ đủ.
Money candidate: VND230000/7 dòng; USD4000cent/3 dòng.
Current model11 K; VND239000/8 dòng; USD4000cent/3 dòng.
A/B overwrite, BASE-Z9000VND giữ nguyên; sáu nhóm đối chiếu.
Offset, missing zero, duplicate và substituted key đều bị bắt.
R14 CURRENCY/R15 MAGNITUDE/R16 LOOKUP_NONE chưa xử lý.
PASS logic fixture/current model; HOLD full scope.
SAP runtime/quyền/load/activation/Query/hiệu năng NOT_EXECUTED.
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao expected phải có phiên bản nhưng không được lấy trực tiếp từ kết quả hàm đang được kiểm?
2. Cùng mười candidate chuẩn áp lần hai không tăng tiền có chứng minh mọi nguồn Delta hoặc additive đều an toàn khi tải lại không?
3. Complete=true cùng tổng 16 raw đã đủ chứng minh nguồn SAP thật không thiếu dữ liệu chưa?
4. Vì sao BASE-Z không xuất hiện trong input lại phải có trong current đúng, trong khi R14–R16 xuất hiện trong input chưa tạo target?
5. Nếu thiếu artifact active nhưng candidate khớp, đâu là khác biệt giữa HOLD current và FAIL candidate?
6. Hai người thấy cùng một total có thể đang kiểm hai phạm vi khác nhau thế nào khi checkpoint, namespace hoặc quyền người xem khác nhau?
7. Sau khi đổi ABAP sang HANA runtime, vì sao vẫn cần giữ expected nghiệp vụ và bổ sung evidence thay vì chỉ chấp nhận request xanh?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Phiên bản làm rõ yêu cầu, cut và chính sách đang được thử; literal/tính tay độc lập giúp bắt một lỗi chưa biết. Tự dùng output làm expected chỉ chứng minh hàm giống chính nó và có thể sao chép lỗi dấu/lookup sang bản chuẩn.
2. Không. Lab dùng overwrite snapshot cùng K nên hiệu ứng lần hai giống lần đầu. Delta/additive cần danh tính sự kiện, thứ tự, dạng ảnh và hợp đồng replay riêng; PASS này không chứng minh provider hoặc runtime SAP có các bảo đảm đó.
3. Chưa. Gói lab còn phải khớp chính xác tập manifest và payload; manifest cũng chỉ bao phủ dữ liệu được cấp. Nó không tự chứng minh một công ty, partition hoặc thay đổi ngoài manifest của nguồn thật đã được cung cấp.
4. BASE-Z là trạng thái baseline không thuộc tập K được overwrite và không có delete trong hợp đồng. R14–R16 thuộc selection nhưng không qua MAP-08, nên được giữ là reject chứ không bị coi ngoài phạm vi. Hai nguyên nhân khác nhau không thể xử lý bằng một phép bỏ dòng chung.
5. HOLD current là thiếu bằng chứng đúng biên/cut, không kết luận current sai. FAIL candidate có diff cụ thể với literal ở cùng phạm vi. Không dùng expected S3 thay artifact thực và không retry để dò trạng thái.
6. S2 có active baseline trong khi S3 có current mới; tổng không ghi cut dễ bị trộn. Bỏ source/company có thể gộp namespace; người xem bị giới hạn có tập khác. Phải xác minh checkpoint, grain, bộ lọc và quyền bằng evidence phù hợp trước so total, không tự mở rộng quyền để làm chúng bằng nhau.
7. Expected nghiệp vụ mô tả điều phải đúng và nên giữ nếu yêu cầu không đổi. SAP nêu khác biệt runtime có thể đổi chuyển kiểu/phép tính; cần artifact từ một phép kiểm được phép tại đúng revision và biên, so từng dòng/biên, không thay expected theo output mới hay dùng PASS JavaScript để xác nhận runtime.

</details>

## Checklist nghiệm thu

- [ ] Case/cut/MAP-08/REF-08/BASE-08 và OFFLINE_ONLY được giữ đúng; thiếu hoặc khác version không được trộn vào v1.
- [ ] Đủ chính xác R01–R16; packet phủ đủ và không giao chồng ID; complete=true được ghi là giả định fixture, không là chứng nhận nguồn thật.
- [ ] K bảy phần giữ primitive string/số không đầu; R01/R07/R09/R10 khác danh tính được kiểm riêng.
- [ ] Disposition đúng 16=10 ACCEPT+3 FILTERED+3 REJECT và in-scope13=10+3; mọi ID/reason có bằng chứng.
- [ ] MAP-08 giữ dấu một lần, month/day nhất quán, reference namespace duy nhất và không mặc định thay dữ liệu lỗi.
- [ ] Candidate đủ mười K/payload theo literal; missing/extra/duplicate/changed đều rỗng, R04 zero còn.
- [ ] Candidate VND7/230000 và USD3/4000 cent cùng sáu nhóm đúng count/sum; không tạo tổng chéo currency.
- [ ] S2 còn baseline3/VND99000; S3 overwrite thành11 K/VND239000/USD4000 cent; BASE-Z được giữ nguyên.
- [ ] Offset cùng nhóm, mất/trùng zero, thay K, sai department và append ảnh cũ đều có phán quyết FAIL với diff thích hợp.
- [ ] Repartition và overwrite lặp không sửa input/expected và không bị diễn giải thành chứng nhận delta, song song hoặc hiệu năng SAP.
- [ ] R14/R15/R16 vẫn được công khai cùng raw/reason và full scope HOLD; sửa v2 cần provenance và phạm vi được phép riêng.
- [ ] Hồ sơ tách PASS logic/current model khỏi SAP load/activation/Query/runtime/quyền NOT_EXECUTED; không có kết nối, thay cấu hình hoặc phát hành thật.

Một gói known-answer tốt không cố khiến mọi cổng xanh. Nó làm rõ cổng nào đã có bằng chứng đúng, cổng nào sai cụ thể và cổng nào còn thiếu thông tin. Giá trị thực hành của bài là nối được raw ID, K, payload, checkpoint và quyết định; không phải học thuộc 230000 hoặc dùng một dòng PASS làm chứng nhận hệ thống.

## Tài liệu tham khảo

Các nguồn SAP dưới đây hỗ trợ khái niệm sản phẩm. TEST-DTP-008-v1, mọi số liệu, bộ lọc, nhãn S0–S3 và mã lỗi là thiết kế tổng hợp của bài. Tên điều khiển và khả năng liên quan DTP/Transformation phải được đối chiếu đúng sản phẩm, release/support package và ABAP/HANA runtime trước công việc kiểm chứng thật. Trang có latest hoặc nội dung chỉ mục không đóng băng landscape của người học.

1. [Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): vai trò suy giá trị đích và định nghĩa tập/cách truyền.
2. [Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941): Full/Delta/filter trong luồng minh họa và phân biệt thử với sản xuất.
3. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): key, update behavior và vùng dữ liệu của cấu hình Standard được trình bày.
4. [Loading Data into the Data Warehouse Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-data-warehouse-layer_cf76d13e-4858-4d7e-a47f-500a69e96b86): load/activation và tính sẵn sàng báo cáo trong tình huống Standard có Write Change Log.
5. [Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731): khác biệt ABAP/HANA runtime; không lấy oracle JavaScript làm evidence runtime.
6. [Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): loại artifact DTP Monitor; nguồn Help xác minh qua nội dung chỉ mục, không giả đã đọc giao diện live.
7. [Maintaining Standard Authorizations](https://learning.sap.com/courses/implementing-authorizations-in-sap-bw-4hana/maintaining-standard-authorizations_b98b2b60-ef18-49fb-9c0c-665e11f6f3a0): phân biệt quyền hành động và quyền phân tích; bài không cấp, sửa hoặc kiểm quyền thật.
