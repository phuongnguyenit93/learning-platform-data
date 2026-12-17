# Kiểm tra cách truyền delta qua từng lớp dữ liệu

> **Trọng tâm bài học:** Kiểm chứng cách truyền delta bằng hợp đồng và artifact riêng tại từng biên nguồn, current, ledger và consumer đúng điểm cắt. **Nguyên tắc cốt lõi:** Giữ danh tính thay đổi, thuộc tính cũ/mới và expected độc lập; tổng đúng hoặc nguồn đã tới cut mới không thay thế bằng chứng từng consumer đã nhận đủ và áp đúng.

## Mục tiêu học tập

- Phân biệt receipt, event, current K, contribution và nhóm G bằng các số đếm của CHAIN-006.
- Đặc tả scope, mode, thứ tự, revision và phiên bản rule cho từng biên dữ liệu.
- Tính snapshot 104/107, biến động thành viên và tiền riêng VND/USD-cent từ baseline cùng manifest.
- Kiểm chứng chuyển kênh cùng amount, xóa zero, replay và đóng gói lại mà không nhầm với sự kiện mới.
- Định vị biên sai bằng full-row, nhóm, contribution và cut thay vì sửa expected theo một tổng khớp.
- Bàn giao phán quyết riêng cho FIN104/OPS107, giữ HOLD khi còn lag hoặc thiếu evidence và nêu phần SAP chưa xác minh.

## 1. Một thay đổi phải được chứng minh ở nhiều biên

Trong một báo cáo SAP Data Analytics, số liệu ở tầng chứng từ đã đúng nhưng báo cáo tổng hợp vẫn sai không nhất thiết là lỗi phép cộng. Lớp trước có thể đã ghi ảnh mới, trong khi lớp sau còn ở điểm cắt cũ; một ánh xạ có thể giữ số tiền nhưng làm mất thuộc tính của ảnh loại; hoặc một lần nhận lại bị hiểu thành một thay đổi nghiệp vụ mới. Câu hỏi của bài là: **thay đổi nào đã đi qua biên nào, dưới dạng ảnh gì, và bằng chứng nào xác nhận trạng thái đích tương ứng?**

Bài thuộc chương **Biến đổi và DTP** trong module **SAP Data Analytics**. Ta kiểm tra quan hệ giữa hợp đồng nguồn, lựa chọn của DTP, biến đổi trường, cập nhật trạng thái chi tiết và truyền tiếp thay đổi tới lớp tổng hợp. Không học lại cách định nghĩa khóa aDSO từ đầu và không xem tất cả đối tượng có nhãn Delta là cùng một cơ chế.

**Giới hạn thực hành:** toàn bộ mã hệ thống, chứng từ, request, event, packet, phiên bản và kết quả dưới đây là dữ liệu tổng hợp. Không có endpoint, thông tin đăng nhập, truy vấn bảng SAP, kết nối, chạy DTP, activation, retry, sửa cấu hình, xóa request hoặc triển khai. JavaScript chỉ xử lý object trong bộ nhớ. Nhãn `REMOVE`, `ADD`, `SYN_*`, sequence và receipt là hợp đồng lab, không phải bản sao định dạng vật lý hay protocol SAP.

Sản phẩm cần bàn giao là một gói bằng chứng có thể kiểm lại: sơ đồ biên bằng lời, hợp đồng từng ảnh, baseline có phiên bản, ma trận request/cut, snapshot độc lập, manifest đóng góp có dấu và phán quyết theo từng người nhận. Một bảng tổng tiền cuối cùng không thay cho các artifact đó.

### 1.1. Phân biệt bốn nghĩa thường bị nhập làm một

| Cụm từ | Câu hỏi thật sự | Ví dụ trong bài | Không chứng minh được |
|---|---|---|---|
| Nguồn có delta | Nguồn công bố những thay đổi nào, theo ngữ nghĩa và thứ tự nào? | AFTER hoặc DELETE tường minh trong hợp đồng lab | Mọi ứng dụng SAP đều phát đủ xóa |
| DTP đọc delta | Người nhận đã đọc phần nào kể từ mốc của chính luồng đó? | Consumer FIN dừng104, OPS tới 107 | Hai consumer cùng watermark |
| Ghi ảnh thay đổi | Đích diễn giải ảnh nhận vào như thế nào? | AFTER thay payload current, không cộng ảnh mới vào tiền cũ | Có đúng phạm vi hoặc quyền thật |
| Truyền tiếp biến động | Tầng sau cần thay đổi gì so với trạng thái nó đã có? | Loại STORE cũ, thêm ONLINE mới | Đã giữ đầy đủ lịch sử SAP |

Một thay đổi số tiền, một thay đổi kênh và một lần nhận lại có thể cho cùng một tổng toàn tập. Chúng vẫn là ba tình huống khác nhau về danh tính, số dòng, nhóm báo cáo và dấu vết kiểm chứng.

## 2. Đọc đặc tính sản phẩm trước khi chọn phép kiểm

SAP mô tả Transformation là quan hệ trường nguồn–đích cùng quy tắc tạo giá trị; DTP quyết định dữ liệu nào được chuyển và cách chuyển giữa các đối tượng. Một nguồn có thể phục vụ các đích qua DTP với lựa chọn và trạng thái delta khác nhau. Vì vậy, phiếu kiểm cần ghi **biên cụ thể**, không chỉ ghi “DTP thành công”. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

Đặc tính delta gồm kiểu ảnh và yêu cầu thứ tự. Tài liệu SAP phân biệt after image với additive và các tổ hợp ảnh; thứ tự có ý nghĩa khi ghi đè, vì ảnh cũ không được thay trạng thái mới. Cách cập nhật phải tương thích đối tượng đích và ảnh nguồn, không suy từ tên trường `amount`. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Trong ví dụ Standard DataStore Object của SAP, activation hợp nhất dữ liệu theo khóa và quy tắc cập nhật; change log phục vụ các đích delta tiếp theo khi được cấu hình. Đây là lý do phải tách load, trạng thái sau activation và phần thay đổi được truyền tiếp. Không suy rằng số dòng của ba vùng đó phải bằng nhau. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

### 2.1. Những điều phải ghi là chưa xác minh

Trước khi áp dụng vào một landscape thật, còn cần xác định sản phẩm/release nguồn và BW, provider/context, cấu trúc và mode được hỗ trợ, quy tắc transformation, loại aDSO, thuộc tính cập nhật và bằng chứng runtime. Bài không cấp sẵn các thông tin đó. Kết luận về fixture không được dùng điền PASS vào các ô chưa có bằng chứng.

Không có quy tắc phổ quát “delta luôn là chênh lệch số học” hoặc “mọi CDS đều có cùng cơ chế xóa”. Tài liệu ODP_CDS phân biệt các tình huống FULL, delta theo trường và CDC; sự trùng lặp do khoảng an toàn cũng là vấn đề phải xét đúng phương thức. Bài chỉ dùng sự kiện đã có danh tính ổn định theo hợp đồng riêng, không gán eventId lab cho CDS hoặc extractor bất kỳ. [SAP Learning: Working with ODP Context — CDS view based extraction](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-odp-context-cds-view-based-extraction_f01df9a0-0e79-4d76-be38-d2cfac4dde42)

### 2.2. Delta nghiệp vụ không phải delta merge của cơ sở dữ liệu

Trong bài, delta là thay đổi cần giải thích giữa hai trạng thái nghiệp vụ tại các cut. Việc có một thao tác cơ sở dữ liệu mang chữ delta không tự xác nhận các chứng từ đã đủ hoặc consumer đã nhận đúng cut. Khi biên nhận AFTER, kiểm ảnh hiện tại; khi biên nhận đóng góp có dấu, kiểm cả phần loại và phần thêm. Hai phép kiểm giải quyết hai hợp đồng khác nhau.

## 3. Đóng hợp đồng cho từng biên trước khi đếm dòng

Luồng logic của tình huống `CHAIN-006-v1` gồm năm artifact, không phải chỉ dẫn tạo đối tượng SAP:

1. `SRC100` là baseline nguồn chuẩn tại cut 100, có đầy đủ scope lab.
2. `DELTA101_107` là bảy thay đổi duy nhất, có thể được giao lại trong chín receipt.
3. `CUR104` và `CUR107` là trạng thái chi tiết được dựng từ AFTER/DELETE theo hợp đồng.
4. `LOG101_107` là manifest logic REMOVE/ADD, đủ khóa và thuộc tính cũ/mới cho các nhóm.
5. `FIN104` và `OPS107` là hai consumer tổng hợp độc lập, nhận các cửa sổ khác nhau.

### 3.1. Bảng hợp đồng biên

| Biên | Grain đầu vào | Phép xử lý logic của lab | Evidence đầu ra | Cổng dừng |
|---|---|---|---|---|
| Nguồn → tập đã chọn | Một sự kiện của đúng stream | Giữ scope, schema, sequence và danh tính E | Receipt, phân loại E, payload trước/sau kiểm | Thiếu phạm vi hoặc gap sequence |
| Tập đã chọn → current | AFTER đầy đủ hoặc DELETE đủ K | AFTER thay cả payload; DELETE bỏ K có mặt | Snapshot current theo K/rev/payload | Sai mode, version, thiếu K, xung đột E |
| Current → ledger | Chuyển từ payload cũ sang mới | REMOVE payload cũ; ADD payload mới | Từng contribution có dấu và số thành viên | Mất thuộc tính cũ hoặc sai dấu |
| Ledger → consumer | Một contribution của event | Cộng tiền và biến động số thành viên theo G | State nhóm, seen contribution và cut consumer | Thiếu manifest, sai cut hoặc replay conflict |
| Consumer → đối chiếu | Snapshot nhóm tại cùng cut | So cả tập G, count và amount với expected | PASS/FAIL/HOLD theo đúng consumer | So FIN104 với chuẩn 107 mà không ghi độ trễ |

Hợp đồng này sử dụng AFTER toàn phần. Một event chỉ đổi amount vẫn phải mang currency và channel đã có hiệu lực. Hợp đồng khác có thể dùng patch hoặc ảnh additive; khi đó bộ kiểm và expected phải được thiết kế lại, không đổi tên mode để tái sử dụng âm thầm.

### 3.2. Ba danh tính tách biệt

- **K** định danh một dòng chứng từ: `[source, client, company, year, ledger, document, item]`.
- **E** định danh một sự kiện của stream tổng hợp giả lập `SYN_STREAM_006`. Cùng E và payload là nhận lại; cùng E khác payload là xung đột.
- **C** định danh contribution của một E, ví dụ `e105:R` và `e105:A`. C dùng để consumer lab phân biệt đóng góp đã nhận; không dùng request mới làm lý do cộng lại.

`ref` A–H chỉ giúp đọc bảng, không thuộc K. Sequence101–107 là thứ tự của một stream đã hợp nhất trong fixture, không phải giả định rằng hai hệ SAP thật tự chia sẻ một bộ đếm. Request, package hay lần chạy không được thêm vào K để che trùng.

### 3.3. Scope, cut và version là các trường khác nhau

Scope `SYN_SCOPE_006` chứa hai source S1/S2, client 100/200 được kê rõ, company 1000/2000, year 2026 và ledger 0L. Không có phép quy đổi tiền. Cut 100/104/107 là phiên bản đầy đủ của trạng thái logic; rev là phiên bản riêng từng K. Một sự kiện có sequence cao hơn nhưng rev không tăng đúng theo hợp đồng sẽ bị chặn.

Thay đổi scope hoặc mapping revision phải lập hồ sơ riêng. Không lấy current có thêm company làm expected cho consumer chỉ được cấp company 1000; cũng không tự giảm scope đang lỗi để chuyển một phép kiểm thành PASS.

Sơ đồ mô tả quan hệ artifact trong fixture, không phải thao tác tạo hoặc chạy đối tượng SAP. Các nhánh FIN/OPS có điểm cắt riêng; nhãn PASS chỉ nói về phép đối chiếu offline.

```mermaid
flowchart TD
    A["SRC100: baseline và scope đã kê"] --> C["Kiểm schema, K, E, seq và replay"]
    B["DELTA101–107: 9 receipt, 7 event"] --> C
    C -->|Thiếu hoặc xung đột| D["FAIL hợp đồng hoặc HOLD evidence"]
    C -->|Đủ điều kiện lab| E["Transformation T1 giữ mode và payload"]
    E --> F["CUR104 và CUR107: AFTER thay, DELETE bỏ K"]
    F --> G["LOG: REMOVE ảnh cũ và ADD ảnh mới"]
    G -->|Cửa sổ 101–104| H["FIN cut104: 6 contribution"]
    G -->|Cửa sổ 101–107| I["OPS cut107: 11 contribution"]
    J["Expected snapshot và nhóm độc lập"] --> K["Đối chiếu K, payload, G và cut"]
    F --> K
    H --> K
    I --> K
    K --> L["PASS đúng cut hoặc HOLD latest"]
    I -->|Cùng cid và chữ ký| M["Repack: receipt tăng, core không đổi"]
    M --> K
```

## 4. Fixture: chứng từ và thay đổi được công bố độc lập

Mọi mã giữ kiểu chuỗi, kể cả `"100"`, `"001"`, `"2026"`. VND dùng đơn vị đồng trong lab; USD dùng cent. `amountMinor` là tên quy ước, không khẳng định scale vật lý của trường SAP. Không cộng VND với USD-cent thành một tổng chung.

### 4.1. Danh mục K bất biến

| ref | source | client | company | year | ledger | document | item |
|---|---|---|---|---|---|---|---|
| A | S1 | 100 | 1000 | 2026 | 0L | 9101 | 001 |
| B | S1 | 100 | 1000 | 2026 | 0L | 9101 | 002 |
| C | S1 | 100 | 1000 | 2026 | 0L | 9102 | 001 |
| D | S1 | 100 | 2000 | 2026 | 0L | 9101 | 001 |
| E | S2 | 100 | 1000 | 2026 | 0L | 9101 | 001 |
| F | S1 | 100 | 1000 | 2026 | 0L | 9103 | 001 |
| G | S1 | 200 | 1000 | 2026 | 0L | 9101 | 001 |
| H | S1 | 100 | 1000 | 2026 | 0L | 9104 | 001 |

A/D/E/G cùng document và item nhưng khác namespace. A/B chỉ khác item. Tập K từng xuất hiện có tám phần tử; không có nghĩa mọi snapshot phải có tám dòng.

### 4.2. Baseline SRC100

| ref | rev | currency | amountMinor | channel |
|---|---:|---|---:|---|
| A | 1 | VND | 100000 | STORE |
| B | 1 | VND | -20000 | STORE |
| C | 1 | USD | 10000 | EXPORT |
| D | 1 | VND | 30000 | B2B |
| E | 1 | VND | 40000 | STORE |
| F | 1 | VND | 0 | ONLINE |
| G | 1 | VND | 5000 | ONLINE |

SRC100 có 7 K hiện hữu, VND 155000 và USD 10000 cent. F bằng 0 vẫn là một thành viên. Loại B có giá trị âm khỏi current sẽ làm tổng VND tăng, không giảm.

### 4.3. Bảy event duy nhất

| E | seq | ref | rev mới | mode lab | currency | amountMinor mới | channel mới |
|---|---:|---|---:|---|---|---:|---|
| e101 | 101 | A | 2 | AFTER | VND | 120000 | STORE |
| e102 | 102 | B | 2 | DELETE | — | — | — |
| e103 | 103 | C | 2 | AFTER | USD | 8000 | EXPORT |
| e104 | 104 | H | 1 | AFTER | VND | 25000 | ONLINE |
| e105 | 105 | A | 3 | AFTER | VND | 120000 | ONLINE |
| e106 | 106 | D | 2 | AFTER | VND | 35000 | B2B |
| e107 | 107 | F | 2 | DELETE | — | — | — |

e105 không đổi amount nhưng đổi channel. e107 không đổi tổng tiền nhưng xóa một K zero. Nếu kiểm chỉ SUM theo currency, cả hai event có thể bị mất mà bộ kiểm vẫn xanh. Nếu chỉ kiểm số dòng cuối, mất e105 vẫn không lộ. Phải có payload và nhóm chuẩn độc lập.

### 4.4. Receipt và packet không phải event mới

| Receipt logic | Các event theo thứ tự giao | Ý nghĩa |
|---|---|---|
| LOAD-A | e101,e102,e103,e104,e102 | 5 receipt; bốn event mới và một replay |
| LOAD-B | e105,e106,e107,e105 | 4 receipt; ba event mới và một replay |
| Tổng | 9 receipt,7 event mới,2 replay | Không phải 9 current và không phải 9 contribution |

Hai consumer bắt đầu từ cùng baseline 100. FIN nhận ledger 101–104 rồi dừng; OPS nhận 101–104 và 105–107. OPS sau đó nhận lại toàn ledger 101–107 trong một packet mới. Cả request name lẫn cách đóng gói có thể khác, nhưng event/contribution đã biết không trở thành tiền mới.

## 5. Tính các trạng thái và đóng góp trước khi chạy mã

### 5.1. Snapshot kỳ vọng độc lập

| ref | rev tại 104 | amount tại 104 | channel tại 104 | rev tại 107 | amount tại 107 | channel tại 107 | currency |
|---|---:|---:|---|---:|---:|---|---|
| A | 2 | 120000 | STORE | 3 | 120000 | ONLINE | VND |
| B | — | — | — | — | — | — | VND |
| C | 2 | 8000 | EXPORT | 2 | 8000 | EXPORT | USD |
| D | 1 | 30000 | B2B | 2 | 35000 | B2B | VND |
| E | 1 | 40000 | STORE | 1 | 40000 | STORE | VND |
| F | 1 | 0 | ONLINE | — | — | — | VND |
| G | 1 | 5000 | ONLINE | 1 | 5000 | ONLINE | VND |
| H | 1 | 25000 | ONLINE | 1 | 25000 | ONLINE | VND |

C104:7 K, VND 220000, USD 8000 cent. C107:6 K, VND 225000, USD 8000 cent. B/F vắng ở 107 nhưng version tombstone vẫn là 2 trong object lab để chặn ảnh cũ; không suy đây là cơ chế lưu vật lý của SAP.

### 5.2. Manifest đóng góp có dấu

Mỗi REMOVE mang payload **cũ**, số thành viên−1 và đối của amount cũ. Mỗi ADD mang payload **mới**, số thành viên+1 và amount mới. Dấu nghiệp vụ âm của B khác với dấu loại; loại B=-20000 tạo contribution+20000. Manifest sau được kê độc lập để so từng dòng, không chỉ so tổng.

| cid | E | seq | ref | side | sourceRev | currency | channel | countDelta | amountDelta |
|---|---|---:|---|---|---:|---|---|---:|---:|
| e101:R | e101 | 101 | A | R | 1 | VND | STORE | -1 | -100000 |
| e101:A | e101 | 101 | A | A | 2 | VND | STORE | 1 | 120000 |
| e102:R | e102 | 102 | B | R | 1 | VND | STORE | -1 | 20000 |
| e103:R | e103 | 103 | C | R | 1 | USD | EXPORT | -1 | -10000 |
| e103:A | e103 | 103 | C | A | 2 | USD | EXPORT | 1 | 8000 |
| e104:A | e104 | 104 | H | A | 1 | VND | ONLINE | 1 | 25000 |
| e105:R | e105 | 105 | A | R | 2 | VND | STORE | -1 | -120000 |
| e105:A | e105 | 105 | A | A | 3 | VND | ONLINE | 1 | 120000 |
| e106:R | e106 | 106 | D | R | 1 | VND | B2B | -1 | -30000 |
| e106:A | e106 | 106 | D | A | 2 | VND | B2B | 1 | 35000 |
| e107:R | e107 | 107 | F | R | 1 | VND | ONLINE | -1 | 0 |

Đây là **11 contribution**, không phải 11 chứng từ. Net101–104:VND+65000,USD−2000 cent,count 0. Net105–107:VND+5000,USD 0,count−1. Baseline cộng net cả cửa sổ cho225000 VND/8000 USD-cent và 6 thành viên. Không đếm số change-log rows làm số giao dịch người dùng đã tạo.

### 5.3. Nhóm G và số chuẩn cho từng consumer

G=`[source,client,company,currency,channel]`. Year/ledger đã cố định trong scope; document/item không thuộc G vì đây là lớp tổng hợp. Bỏ source/client ở G là một quyết định thay grain cần hợp đồng khác, không phải nén dữ liệu vô hại.

| source | client | company | currency | channel | count 104 | sum104 | count 107 | sum107 |
|---|---|---|---|---|---:|---:|---:|---:|
| S1 | 100 | 1000 | VND | STORE | 1 | 120000 | 0 | 0 |
| S1 | 100 | 1000 | VND | ONLINE | 2 | 25000 | 2 | 145000 |
| S1 | 100 | 1000 | USD | EXPORT | 1 | 8000 | 1 | 8000 |
| S1 | 100 | 2000 | VND | B2B | 1 | 30000 | 1 | 35000 |
| S2 | 100 | 1000 | VND | STORE | 1 | 40000 | 1 | 40000 |
| S1 | 200 | 1000 | VND | ONLINE | 1 | 5000 | 1 | 5000 |

Nhóm STORE S1/client 100/company 1000 hết thành viên ở 107 nên không xuất hiện trong snapshot nhóm cuối. Quy ước lab chỉ bỏ nhóm khi count=0 **và** sum=0; không bỏ nhóm chỉ vì sum=0. Một nhóm có hai dòng bù nhau vẫn có hai thành viên.

FIN104 đúng với chuẩn 104 nhưng **chưa tới 107**. So FIN104 với chuẩn 107 cho thiếu ONLINE120000, thừa STORE120000 và thiếu B2B5000; currency VND chỉ lệch5000 nên kiểm tổng che gần hết tác động phân loại. Đây là lag có bằng chứng nếu packet 105–107 chưa nhận, không được tự tuyên bố lỗi mapping.

## 6. Oracle JavaScript chỉ chạy trên object trong bộ nhớ

Đoạn mã tự chứa dùng số nguyên an toàn cho fixture nhỏ. Baseline, events, snapshot kỳ vọng và manifest đóng góp là các literal riêng. Nó không gọi file, mạng, SAP, database hoặc lệnh hệ thống. Packet và schema được kiểm hẹp theo lab; kết quả không chứng nhận protocol, exactly-once hay tính bền sau crash của SAP.

```javascript
"use strict";
let checks=0;
const ok=(v,m)=>{checks++;if(!v)throw Error(m);};
const copy=x=>structuredClone(x);
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const fail=m=>{throw Error(m);};
const own=(x,k)=>Object.prototype.hasOwnProperty.call(x,k);
const K={
 A:["S1","100","1000","2026","0L","9101","001"],
 B:["S1","100","1000","2026","0L","9101","002"],
 C:["S1","100","1000","2026","0L","9102","001"],
 D:["S1","100","2000","2026","0L","9101","001"],
 E:["S2","100","1000","2026","0L","9101","001"],
 F:["S1","100","1000","2026","0L","9103","001"],
 G:["S1","200","1000","2026","0L","9101","001"],
 H:["S1","100","1000","2026","0L","9104","001"]};
const validKey=k=>{
 if(!Array.isArray(k)||k.length!==7||
   ![0,1,2,3,4,5,6].every(i=>own(k,i)&&typeof k[i]==="string"&&k[i].trim()===k[i]&&k[i]!==""))fail("KEY");
 if(!["S1","S2"].includes(k[0])||!["100","200"].includes(k[1])||
   !["1000","2000"].includes(k[2])||k[3]!=="2026"||k[4]!=="0L"||
   !/^\d{4}$/.test(k[5])||!/^\d{3}$/.test(k[6]))fail("KEY_SCOPE");
};
const p=(currency,amount,channel)=>({currency,amount,channel});
const validP=x=>{
 if(!x||typeof x!=="object"||Array.isArray(x)||Object.keys(x).sort().join()!=="amount,channel,currency")fail("PAYLOAD");
 if(typeof x.currency!=="string"||!["VND","USD"].includes(x.currency))fail("CURRENCY");
 if(!Number.isSafeInteger(x.amount))fail("AMOUNT");
 if(typeof x.channel!=="string"||!["STORE","ONLINE","EXPORT","B2B"].includes(x.channel))fail("CHANNEL");
};
const row=(k,rev,payload)=>({k:copy(k),rev,p:copy(payload)});
const baseline=[
 row(K.A,1,p("VND",100000,"STORE")),row(K.B,1,p("VND",-20000,"STORE")),
 row(K.C,1,p("USD",10000,"EXPORT")),row(K.D,1,p("VND",30000,"B2B")),
 row(K.E,1,p("VND",40000,"STORE")),row(K.F,1,p("VND",0,"ONLINE")),
 row(K.G,1,p("VND",5000,"ONLINE"))];
const after=(id,seq,k,rev,payload)=>({id,seq,k:copy(k),rev,mode:"AFTER",p:copy(payload)});
const del=(id,seq,k,rev)=>({id,seq,k:copy(k),rev,mode:"DELETE"});
const events=[
 after("e101",101,K.A,2,p("VND",120000,"STORE")),del("e102",102,K.B,2),
 after("e103",103,K.C,2,p("USD",8000,"EXPORT")),
 after("e104",104,K.H,1,p("VND",25000,"ONLINE")),
 after("e105",105,K.A,3,p("VND",120000,"ONLINE")),
 after("e106",106,K.D,2,p("VND",35000,"B2B")),del("e107",107,K.F,2)];
const canonicalRows=xs=>xs.map(x=>[x.k,x.rev,x.p.currency,x.p.amount,x.p.channel])
 .sort((a,b)=>JSON.stringify(a[0]).localeCompare(JSON.stringify(b[0])));
const expected104=[
 [["S1","100","1000","2026","0L","9101","001"],2,"VND",120000,"STORE"],
 [["S1","100","1000","2026","0L","9102","001"],2,"USD",8000,"EXPORT"],
 [["S1","100","2000","2026","0L","9101","001"],1,"VND",30000,"B2B"],
 [["S2","100","1000","2026","0L","9101","001"],1,"VND",40000,"STORE"],
 [["S1","100","1000","2026","0L","9103","001"],1,"VND",0,"ONLINE"],
 [["S1","200","1000","2026","0L","9101","001"],1,"VND",5000,"ONLINE"],
 [["S1","100","1000","2026","0L","9104","001"],1,"VND",25000,"ONLINE"]];
const expected107=[
 [["S1","100","1000","2026","0L","9101","001"],3,"VND",120000,"ONLINE"],
 [["S1","100","1000","2026","0L","9102","001"],2,"USD",8000,"EXPORT"],
 [["S1","100","2000","2026","0L","9101","001"],2,"VND",35000,"B2B"],
 [["S2","100","1000","2026","0L","9101","001"],1,"VND",40000,"STORE"],
 [["S1","200","1000","2026","0L","9101","001"],1,"VND",5000,"ONLINE"],
 [["S1","100","1000","2026","0L","9104","001"],1,"VND",25000,"ONLINE"]];
const sortExpected=x=>copy(x).sort((a,b)=>JSON.stringify(a[0]).localeCompare(JSON.stringify(b[0])));
const expectedLedger=[
 ["e101:R","e101",101,"A","R",1,"VND","STORE",-1,-100000],
 ["e101:A","e101",101,"A","A",2,"VND","STORE",1,120000],
 ["e102:R","e102",102,"B","R",1,"VND","STORE",-1,20000],
 ["e103:R","e103",103,"C","R",1,"USD","EXPORT",-1,-10000],
 ["e103:A","e103",103,"C","A",2,"USD","EXPORT",1,8000],
 ["e104:A","e104",104,"H","A",1,"VND","ONLINE",1,25000],
 ["e105:R","e105",105,"A","R",2,"VND","STORE",-1,-120000],
 ["e105:A","e105",105,"A","A",3,"VND","ONLINE",1,120000],
 ["e106:R","e106",106,"D","R",1,"VND","B2B",-1,-30000],
 ["e106:A","e106",106,"D","A",2,"VND","B2B",1,35000],
 ["e107:R","e107",107,"F","R",1,"VND","ONLINE",-1,0]];
const idK=k=>JSON.stringify(k);
const makeSource=xs=>{
 const s={cut:100,rows:new Map(),versions:new Map(),seen:new Map(),ledger:[],receipts:0,applied:0,duplicates:0};
 for(const x of xs){validKey(x.k);validP(x.p);if(x.rev!==1||s.rows.has(idK(x.k)))fail("BASELINE");
  s.rows.set(idK(x.k),copy(x));s.versions.set(idK(x.k),x.rev);}
 return s;
};
const contribution=(e,side,x)=>({cid:e.id+":"+side,eid:e.id,seq:e.seq,k:copy(x.k),side,
 rev:x.rev,currency:x.p.currency,channel:x.p.channel,countDelta:side==="R"?-1:1,
 amountDelta:side==="R"?0-x.p.amount:x.p.amount});
function applyDeliveries(input,deliveries){
 const s=copy(input);
 for(const e of deliveries){
  validKey(e.k);
  if(typeof e.id!=="string"||!/^e\d{3}$/.test(e.id)||!Number.isSafeInteger(e.seq)||
    !Number.isSafeInteger(e.rev)||e.rev<1)fail("EVENT_SCHEMA");
  if(e.mode==="AFTER")validP(e.p);
  else if(e.mode!=="DELETE"||own(e,"p"))fail("MODE_SHAPE");
  const signature=JSON.stringify([e.seq,e.k,e.rev,e.mode,
   e.mode==="AFTER"?[e.p.currency,e.p.amount,e.p.channel]:null]);
  if(s.seen.has(e.id)){
   if(s.seen.get(e.id)!==signature)fail("EVENT_CONFLICT");
   s.receipts++;s.duplicates++;continue;
  }
  if(e.seq!==s.cut+1)fail("SEQUENCE");
  const k=idK(e.k),old=s.rows.get(k),last=s.versions.get(k)||0;
  if(e.rev!==last+1)fail("REVISION");
  if(e.mode==="DELETE"&&!old)fail("DELETE_MISSING");
  if(old)s.ledger.push(contribution(e,"R",old));
  if(e.mode==="AFTER"){
   const next=row(e.k,e.rev,e.p);s.rows.set(k,next);s.ledger.push(contribution(e,"A",next));
  }else s.rows.delete(k);
  s.versions.set(k,e.rev);s.seen.set(e.id,signature);s.cut=e.seq;s.receipts++;s.applied++;
 }
 return s;
}
const groupKey=x=>JSON.stringify([x.k[0],x.k[1],x.k[2],x.currency,x.channel]);
const changeGroup=(groups,g,dc,da)=>{
 const old=groups.get(g)||{count:0,sum:0},next={count:old.count+dc,sum:old.sum+da};
 if(!Number.isSafeInteger(next.count)||!Number.isSafeInteger(next.sum))fail("GROUP_RANGE");
 groups.set(g,next);
};
const groupsOf=xs=>{const g=new Map();for(const x of xs)changeGroup(g,groupKey({...x,...x.p}),1,x.p.amount);return g;};
const normalizedGroups=g=>[...g].filter(([,v])=>{
 if(v.count<0||(v.count===0&&v.sum!==0))fail("GROUP_STATE");return v.count!==0;
}).sort((a,b)=>a[0].localeCompare(b[0]));
const totals=xs=>xs.reduce((a,x)=>(a[x.p.currency]+=x.p.amount,a),{VND:0,USD:0});
const fromExpected=xs=>xs.map(([k,rev,c,a,h])=>row(k,rev,p(c,a,h)));
const expectedGroups104=[
 [["S1","100","1000","VND","STORE"],1,120000],
 [["S1","100","1000","VND","ONLINE"],2,25000],
 [["S1","100","1000","USD","EXPORT"],1,8000],
 [["S1","100","2000","VND","B2B"],1,30000],
 [["S2","100","1000","VND","STORE"],1,40000],
 [["S1","200","1000","VND","ONLINE"],1,5000]];
const expectedGroups107=[
 [["S1","100","1000","VND","ONLINE"],2,145000],
 [["S1","100","1000","USD","EXPORT"],1,8000],
 [["S1","100","2000","VND","B2B"],1,35000],
 [["S2","100","1000","VND","STORE"],1,40000],
 [["S1","200","1000","VND","ONLINE"],1,5000]];
const literalGroups=xs=>new Map(xs.map(([k,count,sum])=>[JSON.stringify(k),{count,sum}]));
const manifest=s=>s.ledger.map(x=>[x.cid,x.eid,x.seq,
 Object.keys(K).find(r=>same(K[r],x.k)),x.side,x.rev,x.currency,x.channel,x.countDelta,x.amountDelta]);
const sourceCore=s=>JSON.stringify([s.cut,canonicalRows([...s.rows.values()]),[...s.versions].sort(),
 [...s.seen].sort(),s.ledger]);
const source0=makeSource(baseline),frozenInput=JSON.stringify([baseline,events,K]);
const source104=applyDeliveries(source0,[...events.slice(0,4),events[1]]);
const source107=applyDeliveries(source104,[...events.slice(4),events[4]]);
ok(source0.rows.size===7&&same(totals(baseline),{VND:155000,USD:10000}),"C100");
ok(source104.cut===104&&source104.rows.size===7,"C104 count");
ok(same(canonicalRows([...source104.rows.values()]),sortExpected(expected104)),"C104 payload");
ok(same(totals([...source104.rows.values()]),{VND:220000,USD:8000}),"C104 money");
ok(source107.cut===107&&source107.rows.size===6&&source107.versions.size===8,"C107 counts");
ok(same(canonicalRows([...source107.rows.values()]),sortExpected(expected107)),"C107 payload");
ok(same(totals([...source107.rows.values()]),{VND:225000,USD:8000}),"C107 money");
ok(source107.receipts===9&&source107.applied===7&&source107.duplicates===2,"receipt partition");
ok(same(manifest(source107),expectedLedger),"all eleven contributions");
ok(same(normalizedGroups(groupsOf([...source104.rows.values()])),normalizedGroups(literalGroups(expectedGroups104))),"C104 groups");
ok(same(normalizedGroups(groupsOf([...source107.rows.values()])),normalizedGroups(literalGroups(expectedGroups107))),"C107 groups");
const ledgerRebuild=(base,log)=>{const g=groupsOf(base);for(const x of log)changeGroup(g,groupKey(x),x.countDelta,x.amountDelta);return g;};
ok(same(normalizedGroups(ledgerRebuild(baseline,source104.ledger)),normalizedGroups(literalGroups(expectedGroups104))),"baseline plus first window");
ok(same(normalizedGroups(ledgerRebuild(baseline,source107.ledger)),normalizedGroups(literalGroups(expectedGroups107))),"baseline plus all windows");
const makeConsumer=name=>({name,cut:100,groups:groupsOf(baseline),seen:new Map(),receipts:0,duplicates:0});
const packet=(target,from,to,log)=>({source:"SYN_CUR",target,scope:"SYN_SCOPE_006",rule:"T1",from,to,
 complete:true,ids:log.map(x=>x.cid),rows:copy(log)});
const validContribution=x=>{
 validKey(x.k);
 if(typeof x.eid!=="string"||!/^e\d{3}$/.test(x.eid)||!["R","A"].includes(x.side)||
   x.cid!==x.eid+":"+x.side||!Number.isSafeInteger(x.seq)||!Number.isSafeInteger(x.rev)||x.rev<1)fail("CONTRIBUTION");
 validP(p(x.currency,x.amountDelta,x.channel));
 if(x.countDelta!==(x.side==="R"?-1:1))fail("COUNT_DELTA");
};
function consume(input,b){
 if(b.source!=="SYN_CUR"||b.target!==input.name||b.scope!=="SYN_SCOPE_006"||b.rule!=="T1")fail("BOUNDARY");
 if(b.complete!==true||!Number.isSafeInteger(b.from)||!Number.isSafeInteger(b.to)||b.from>b.to||
   b.to<101||b.from<101||!Array.isArray(b.ids)||!Array.isArray(b.rows)||
   !same(b.ids,b.rows.map(x=>x.cid))||new Set(b.ids).size!==b.ids.length)fail("MANIFEST");
 const s=copy(input),newRows=[];
 for(const x of b.rows){
  validContribution(x);if(x.seq<b.from||x.seq>b.to)fail("PACKET_RANGE");
  const signature=JSON.stringify([x.cid,x.eid,x.seq,x.k,x.side,x.rev,x.currency,x.channel,x.countDelta,x.amountDelta]);
  if(s.seen.has(x.cid)){
   if(s.seen.get(x.cid)!==signature)fail("CONTRIBUTION_CONFLICT");s.duplicates++;
  }else{
   if(x.seq<=input.cut)fail("OLD_UNSEEN");newRows.push(x);
   s.seen.set(x.cid,signature);changeGroup(s.groups,groupKey(x),x.countDelta,x.amountDelta);
  }
  s.receipts++;
 }
 if(b.to>input.cut){
  if(b.from>input.cut+1)fail("CONSUMER_GAP");
  const seqs=[...new Set(newRows.map(x=>x.seq))].sort((a,b)=>a-b);
  if(seqs.length!==b.to-input.cut||seqs.some((v,i)=>v!==input.cut+1+i))fail("CONSUMER_COVERAGE");
  s.cut=b.to;
 }else if(newRows.length)fail("REPLAY_RANGE");
 normalizedGroups(s.groups);return s;
}
const p104=packet("FIN",101,104,source104.ledger);
const fin104=consume(makeConsumer("FIN"),p104);
const ops104=consume(makeConsumer("OPS"),{...copy(p104),target:"OPS"});
const p107=packet("OPS",105,107,source107.ledger.filter(x=>x.seq>=105));
const ops107=consume(ops104,p107);
const consumerCore=x=>JSON.stringify([x.name,x.cut,normalizedGroups(x.groups),[...x.seen].sort()]);
ok(fin104.cut===104&&ops107.cut===107,"independent consumer cuts");
ok(same(normalizedGroups(fin104.groups),normalizedGroups(literalGroups(expectedGroups104))),"FIN104");
ok(same(normalizedGroups(ops107.groups),normalizedGroups(literalGroups(expectedGroups107))),"OPS107");
ok(!same(normalizedGroups(fin104.groups),normalizedGroups(ops107.groups)),"lag is explicit");
const repacked=consume(ops107,packet("OPS",101,107,source107.ledger));
ok(consumerCore(repacked)===consumerCore(ops107),"repack core unchanged");
ok(repacked.receipts===22&&repacked.duplicates===11,"consumer receipts not money");
ok(fin104.seen.size===6&&ops107.seen.size===11,"consumer independent seen sets");
const expectSourceError=(input,bad,code)=>{
 const before=sourceCore(input);let e="NO_ERROR";
 try{applyDeliveries(input,bad);}catch(x){e=x.message;}
 ok(e===code,"source negative "+code+" got "+e);ok(sourceCore(input)===before,"source immutable");
};
expectSourceError(source0,[events[1]],"SEQUENCE");
expectSourceError(source0,[{...copy(events[0]),rev:3}],"REVISION");
expectSourceError(source107,[{...copy(events[0]),p:p("VND",999,"STORE")}],"EVENT_CONFLICT");
expectSourceError(source0,[{...copy(events[0]),p:p(["VND"],120000,"STORE")}],"CURRENCY");
expectSourceError(source0,[{...copy(events[0]),p:p("VND","120000","STORE")}],"AMOUNT");
const hole=copy(events[0]);delete hole.k[3];expectSourceError(source0,[hole],"KEY");
expectSourceError(source0,[{...copy(events[0]),k:[...K.A.slice(0,6),1]}],"KEY");
expectSourceError(source104,[{...del("e105",105,K.B,3)}],"DELETE_MISSING");
expectSourceError(source0,[{...copy(events[0]),mode:"DELETE"}],"MODE_SHAPE");
expectSourceError(source0,[events[0],events[2]],"SEQUENCE");
expectSourceError(source0,[{...copy(events[0]),k:["S1","100","3000","2026","0L","9101","001"]}],"KEY_SCOPE");
const expectConsumerError=(input,bad,code)=>{
 const before=consumerCore(input);let e="NO_ERROR";
 try{consume(input,bad);}catch(x){e=x.message;}
 ok(e===code,"consumer negative "+code+" got "+e);ok(consumerCore(input)===before,"consumer immutable");
};
expectConsumerError(ops104,{...copy(p107),scope:"OTHER"},"BOUNDARY");
expectConsumerError(ops104,{...copy(p107),complete:false},"MANIFEST");
expectConsumerError(ops104,{...copy(p107),rows:p107.rows.slice(1)},"MANIFEST");
expectConsumerError(makeConsumer("OPS"),copy(p107),"CONSUMER_GAP");
const conflict=packet("OPS",101,107,source107.ledger);conflict.rows[0].amountDelta--;
expectConsumerError(ops107,conflict,"CONTRIBUTION_CONFLICT");
const badCount=copy(p107);badCount.rows[0].countDelta=1;
expectConsumerError(ops104,badCount,"COUNT_DELTA");
const loseZero=copy(p107);loseZero.rows=loseZero.rows.filter(x=>x.eid!=="e107");loseZero.ids=loseZero.rows.map(x=>x.cid);
expectConsumerError(ops104,loseZero,"CONSUMER_COVERAGE");
const wrongOld=copy(source107.ledger);wrongOld.find(x=>x.cid==="e105:R").channel="ONLINE";
ok(!same(normalizedGroups(ledgerRebuild(baseline,wrongOld)),normalizedGroups(literalGroups(expectedGroups107))),"old group must be STORE");
const wrongSign=copy(source107.ledger);wrongSign.find(x=>x.cid==="e102:R").amountDelta=-20000;
let wrongSignDetected=false;
try{wrongSignDetected=!same(normalizedGroups(ledgerRebuild(baseline,wrongSign)),normalizedGroups(literalGroups(expectedGroups107)));}
catch(e){wrongSignDetected=e.message==="GROUP_STATE";}
ok(wrongSignDetected,"removing negative is positive");
const wrongZero=source104.rows.values();const noZero=[...wrongZero].filter(x=>x.p.amount!==0);
ok(same(totals(noZero),{VND:220000,USD:8000})&&noZero.length===6,"zero omission sum unchanged");
ok(!same(canonicalRows(noZero),sortExpected(expected104)),"zero omission row diff");
const offset=copy([...source107.rows.values()]);
offset.find(x=>same(x.k,K.A)).p.amount+=1000;offset.find(x=>same(x.k,K.H)).p.amount-=1000;
ok(same(totals(offset),{VND:225000,USD:8000}),"offset preserves money");
ok(same(normalizedGroups(groupsOf(offset)),normalizedGroups(literalGroups(expectedGroups107))),"offset preserves all groups");
ok(!same(canonicalRows(offset),sortExpected(expected107)),"offset fails payload");
ok(source107.ledger.filter(x=>x.eid==="e105").length===2,"same amount channel move retained");
ok(source107.ledger.find(x=>x.cid==="e107:R").amountDelta===0,"zero deletion retained");
const separateNoop=applyDeliveries(source107,[after("e108",108,K.A,4,p("VND",120000,"ONLINE"))]);
ok(separateNoop.applied===8&&separateNoop.duplicates===2&&separateNoop.cut===108,"new same-payload event is not replay");
ok(separateNoop.rows.size===6&&same(totals([...separateNoop.rows.values()]),{VND:225000,USD:8000}),"separate no-op keeps business money");
const reordered=copy(events[0]);reordered.p={channel:"STORE",amount:120000,currency:"VND"};
ok(sourceCore(applyDeliveries(source107,[reordered]))===sourceCore(source107),"property order is not payload conflict");
ok(JSON.stringify([baseline,events,K])===frozenInput,"literal inputs unchanged");
console.log("PASS",checks,"checks; source9=7+2; current6/ever8; contributions11; VND225000/USD8000cent; FIN104/OPS107");
```

### 6.1. Đọc kết quả mà không nâng phạm vi bằng chứng

Khi chạy nguyên khối, oracle báo 69 checks PASS. Kết quả chính vẫn là 9 receipt nguồn, 7 event áp dụng, 2 replay, 6 current K và 11 contribution. Ba phép kiểm cuối dùng nhánh độc lập e108 và một lần nhận lại có thứ tự thuộc tính khác; không cộng nhánh đó vào manifest101–107 hoặc ghi fixture chính có tám event mới.

Hàm applyDeliveries làm việc trên bản sao. Nếu batch có event hợp lệ trước rồi event sai thứ tự sau, hàm không trả state nửa batch và không sửa object đầu vào. Đây là thuộc tính của hàm JavaScript thuần bộ nhớ; không chứng minh transaction của DTP hoặc activation SAP có cùng ranh giới.

Chữ ký được tạo từ danh sách trường có thứ tự xác định. Hai object cùng currency/amount/channel nhưng thứ tự property khác không nên bị gọi là xung đột. Ngược lại, cùng E mà amount đổi dù chỉ một đơn vị vẫn bị chặn. Khi dùng hệ thống thật, còn phải xác minh danh tính và độ bền của bằng chứng nhận lại; không tạo eventId từ thời gian nhận.

Nhánh e108 giữ nguyên payload nghiệp vụ nhưng có E, sequence và rev mới. Nó được áp dụng theo hợp đồng lab; tiền không tăng. Thuật toán lab phát cặp REMOVE/ADD để giữ lịch sử sự kiện dù net 0. **Không suy rằng change log vật lý SAP luôn sinh hai dòng cho mọi no-op.** Khác biệt runtime phải được kiểm riêng theo cấu hình và tài liệu áp dụng.

### 6.2. Các cổng kiểm không thay thế nhau

| Cổng | Ca kiểm đại diện | Kết quả lab | Điều vẫn chưa chứng minh |
|---|---|---|---|
| Schema | Currency là array hoặc amount là chuỗi | CURRENCY/AMOUNT | Kiểu dữ liệu nguồn SAP thật |
| K | Thiếu slot array, item là số | KEY | K đủ cho mọi nguồn ngoài fixture |
| Order | Bắt đầu từ e102 khi cut 100 | SEQUENCE | Serialization của provider thật |
| Revision | A nhảy từ 1 lên 3 | REVISION | Mọi extractor có rev như lab |
| Identity | e101 nhận lại với amount 999 | EVENT_CONFLICT | Dedup bền sau restart |
| Scope | Company 3000 | KEY_SCOPE | Quyền thực của người xem |
| Consumer | Nhận 105–107 khi còn cut 100 | CONSUMER_GAP | Tự phục hồi phần thiếu |
| Coverage | Bỏ contribution e107 zero | CONSUMER_COVERAGE | Header tự chứng minh nguồn đầy đủ |
| Group | Ảnh loại e105 bị đổi STORE thành ONLINE | Khác nhóm dù tổng khớp | Các chiều phân tích ngoài G |
| Payload | A+1000, H−1000 cùng nhóm | Tổng/nhóm khớp; full-row sai | Mọi biến đổi phức tạp đã được phủ |

Cờ complete=true là dữ kiện được cấp cho fixture. Hàm kiểm header khớp tập cid nhận và sequence trong cửa sổ. Nếu một bên sửa cả dữ liệu, header lẫn cut để che thiếu, cần nguồn độc lập kiểm tính đầy đủ; bộ xử lý không thể suy ra chứng từ chưa từng được công bố.

Trong main case, mỗi event đều sinh ít nhất một contribution, kể cả e107 bằng 0. Do đó, oracle dùng tập seq trong packet để kiểm coverage. Luồng thật có event không phát contribution, cửa sổ rỗng hoặc nhiều substream cần manifest/cursor contract khác; không sao chép điều kiện seqs.length === to-cut sang luồng đó.

## 7. Đối chiếu qua từng biên bằng artifact phù hợp

### 7.1. Biên nguồn và lựa chọn: đã nhận đúng cái gì?

Đối với chín receipt được cấp, cần giải trình đủ bảy event và hai nhận lại. Receipt giữ nguồn gốc giao nhận; tập event giữ ý nghĩa thay đổi. Packet đóng gói lại không cho phép bỏ lịch sử nhận hoặc tăng số event đã áp dụng. Chỉ có số dòng nhận mà không có E/payload thì không phân biệt được hai dòng hợp lệ cùng amount với một event gửi lại.

Phiếu chọn dữ liệu phải ghi scope tại cả hai đầu biên. Company 2000 xuất hiện ở D và e106. Nếu filter bỏ e106 nhưng scope nghiệm thu vẫn gồm company 2000, kết quả là thiếu thay đổi. Nếu yêu cầu chỉ có company 1000, cần baseline và expected riêng; không lấy tổng toàn scope trừ một số tiền đoán.

DELETE chỉ có K không mang channel. Không chọn delete ONLINE bằng cách lọc trường channel không tồn tại rồi kết luận không có xóa. Phải hiểu provider phát trường nào và tầng nào còn payload cũ. Trong lab, DELETE vào current bằng K; channel cũ được lấy từ current trước khi xóa để tạo REMOVE. Đây là hợp đồng thiết kế, không phải lời khuyên đọc bảng vật lý SAP.

Thiếu evidence nguồn thì ghi HOLD_SOURCE_COVERAGE. Chuỗi event 101–107 liên tục trên tập được cấp không chứng minh mọi giao dịch thật đều được extractor nhìn thấy. Đúng trên tập được công bố và tính đầy đủ của tập nguồn là hai lớp chứng minh khác nhau.

### 7.2. Biên Transformation: giữ đúng mode, khóa và ngữ nghĩa

Ánh xạ không chỉ mang amount đi tiếp. Hồ sơ phải trả lời: K còn đủ bảy phần không; currency giữ hay quy đổi; amount đã có dấu hay là magnitude+D/C; channel theo thời điểm nào; mode còn phân biệt AFTER/DELETE hay đã biến thành chuỗi trống.

CHAIN-006 dùng amount đã có dấu nghiệp vụ, không quy đổi. Nếu áp lại dấu âm cho B trước khi xóa, phần loại có thể thành −20000 thay vì +20000, gây lệch40000. Nếu dùng channel ONLINE hiện tại cho cả ảnh loại và ảnh thêm của e105, tổng VND vẫn 225000 nhưng STORE thừa 120000 và ONLINE thiếu 120000.

Rule T1 phải cố định cho cả cửa sổ. Nếu mapping channel đổi hồi tố giữa hai lần truyền, cần ảnh sửa hoặc cầu nối riêng. Không dùng lookup hiện tại tái tạo ảnh loại cũ nếu chưa có chính sách hiệu lực. Câu hỏi amount đúng phải đi cùng câu hỏi amount thuộc nhóm nào vào thời điểm đóng góp.

Evidence gồm schema sau biến đổi, disposition từng E, phiên bản rule, cặp input/output đã kiểm và dữ liệu chưa xử lý. Ảnh chụp một ô mapping không chứng minh áp đúng cho mọi record mode.

### 7.3. Biên current: ảnh sau không phải lượng tăng

A từ baseline 100000 nhận AFTER120000 thì current là 120000, không phải 220000. Khi A chuyển ONLINE mà amount vẫn 120000, current chỉ có một A rev 3. Nhận lại e105 không được tạo thêm A hoặc cộng 120000 lần nữa.

DELETE B loại dòng−20000 nên tổng tăng 20000. DELETE F loại dòng 0 nên tổng không đổi nhưng K giảm một. Biến DELETE F thành AFTER0 giữ tiền đúng nhưng F vẫn tồn tại. Đó là lỗi trạng thái, khác với zero suppression của báo cáo.

Current104/107 phải so full-row với literal đúng cut. K có mặt nhưng rev/channel sai là changed, không phải missing. K mới thay K cũ cùng amount không được coi là khớp nhờ COUNT/SUM. Evidence cần tách missing, extra, duplicate và changed, thay vì chỉ một cờ lệch tiền.

### 7.4. Biên ledger: giải thích được thay đổi theo chiều

Phải nối được contribution về E và K/payload cũ hoặc mới. SourceRev, side, channel, currency và amountDelta là một bộ ngữ nghĩa. Bỏ sourceRev rồi chỉ giữ cid khiến người đọc không biết phần loại đang trừ phiên bản nào khi K được sửa nhiều lần.

Net ledger 101–107 là +70000 VND và −2000 USD-cent, không phải current. Cộng baseline 155000 VND/10000 USD-cent mới ra 225000 VND/8000 USD-cent. Báo cáo net-change hợp lệ có thể hiện+70000 VND, báo cáo current hiện 225000 VND; hai con số khác nhau không tự chứng minh một báo cáo sai.

Số thành viên là kiểm soát độc lập trong lab. Nếu chỉ truyền amountDelta, e107 bằng 0 có thể bị bỏ mà không lộ. CountDelta/amountDelta giải thích số thành viên nhóm nhưng không thay K chi tiết. A/H bù 1000 trong cùng G thì cả count lẫn SUM nhóm vẫn đúng.

### 7.5. Biên consumer: mốc riêng, không mượn mốc của nguồn

FIN104 nhận sáu contribution của bốn event đầu, không phải sáu chứng từ mới. OPS107 nhận mười một contribution của bảy event. Source hoàn thành 107 không làm FIN tự hoàn thành 107; process chain xanh không thay evidence đích đã ghi và đối chiếu đúng cut.

Consumer so cid và chữ ký. Cùng cid/payload chỉ tăng receipt/duplicate trong object, không đổi tiền hoặc cut; cùng cid khác payload bị chặn. Đây là idempotence của hàm trong phiên bộ nhớ, không chứng nhận cơ chế xác nhận nhận hoặc retention của hệ thống thật.

Header ghi target FIN/OPS và rule T1. Giao packet OPS cho FIN phải bị BOUNDARY chặn trước mutation. Thực tế còn phải kiểm quyền, hợp đồng đối tượng và vận hành; tên target trong JSON không chứng minh quyền truy cập.

## 8. Chẩn đoán khác biệt: sai dữ liệu, khác cut hay khác câu hỏi?

### 8.1. Ma trận phán quyết theo từng so sánh

| Tập được kiểm | Chuẩn đối chiếu | Phán quyết lab | Lý do |
|---|---|---|---|
| CUR104 | Snapshot 104 | PASS_LOGIC | Đủ 7 K/payload,220000 VND/8000 USD-cent |
| CUR107 | Snapshot 107 | PASS_LOGIC | Đủ 6 K/payload,225000 VND/8000 USD-cent |
| FIN104 | Nhóm104 | PASS_AT_CUT104 | Đúng trạng thái đã nhận, không nói đã tới 107 |
| FIN104 | Nhóm107 | HOLD_LAG_EVIDENCE | Cửa sổ105–107 chưa nhận; chưa đủ latest |
| OPS107 | Nhóm107 | PASS_AT_CUT107 | Đúng 11 contribution và 5 G cuối |
| OPS107 nhận lại101–107 | Nhóm107 | PASS_REPLAY_LOGIC | Core không đổi; receipt 11→22, duplicate 0→11 |
| Candidate mất e105 | Nhóm107 | FAIL_GROUP | Currency có thể khớp nhưng sai STORE/ONLINE |
| Candidate mất e107 | Nhóm107 | FAIL_COUNT_OR_COVERAGE | Tiền khớp nhưng thừa zero hoặc thiếu seq |

Không đổi HOLD thành PASS chỉ vì chấp nhận xem dữ liệu cũ. Nếu yêu cầu được đổi thành cut 104, ghi PASS cho cut 104; yêu cầu 107 vẫn chưa đáp ứng. Ngược lại, không kết luận FAIL mapping nếu evidence chỉ cho thấy consumer chưa được cấp cửa sổ mới.

### 8.2. Giữ nguyên expected khi điều tra

Giả sử OPS có 225000 VND/8000 USD-cent nhưng A=121000,H=24000. Hai dòng cùng G nên mọi SUM nhóm khớp. Ghi changed A/H và định vị biên đầu tiên sai payload; không sửa expected theo candidate để làm kiểm qua.

Giả sử STORE S1/client 100 còn 120000, ONLINE chỉ 25000 nhưng tổng VND 225000. Kiểm e105:R/A. Nếu source/current đúng còn ledger dùng ONLINE cho cả hai phía, biên sai đầu tiên là current→contribution. Nếu ledger đúng mà consumer sai, xem membership/cid/target/rule và cut của consumer. Không nhảy thẳng tới kết luận extractor thiếu delta.

FIN104 có 220000 VND, OPS107 có 225000 VND. Chênh 5000 chỉ là net currency của cửa sổ 105–107; còn chuyển 120000 STORE→ONLINE và xóa F0. Giữ manifest chi tiết thay vì tìm một chứng từ 5000 bất kỳ để giải thích toàn bộ.

### 8.3. Phân biệt không có contribution với không có thay đổi

Không có ảnh có thể do nguồn không đổi, filter loại, chưa activation, consumer đã đọc, quá khoảng lưu hoặc thực sự thiếu. Mỗi lý do cần evidence cụ thể. Oracle không mô hình hóa hết các trường hợp đó; nó cung cấp một tập đúng để chỉ ra evidence còn thiếu.

Một E cùng payload nhưng rev mới có thể cần bằng chứng phiên bản dù tổng không đổi; nhánh e108 minh họa. Hệ thống thật có thể không phát change log khi payload không đổi. Khi đó, thiếu cặp R/A có thể hợp lệ; so đúng artifact theo cấu hình, không bắt SAP sinh hàng giống lab.

## 9. Bộ lọc, xóa và thay đổi cấu hình không phải lối tắt

### 9.1. Khi scope chuyển từ tất cả kênh sang ONLINE

Không lấy một baseline toàn scope rồi chỉ nhận AFTER có channel ONLINE, bỏ mọi DELETE không có channel và tuyên bố đó là delta cho ONLINE. A đang STORE chuyển ONLINE cần được thêm vào tập ONLINE; một dòng ONLINE rời tập hoặc bị xóa cũng cần được xử lý theo hợp đồng. Filter chỉ nhìn payload mới không nhất thiết biểu đạt cả hai hướng.

Để thiết kế phạm vi mới, hồ sơ cần ghi baseline mới, quy tắc vào/ra phạm vi, dữ liệu cũ cần giải thích, cursor hoặc subscription liên quan và artifact nghiệm thu. Bài chỉ phân tích giấy tờ và fixture; không tự đổi DTP filter, reset delta, init lại hoặc xóa dữ liệu.

Đừng nhầm việc bỏ một trường khỏi phần trình bày với việc loại một phần K khỏi luồng. Cần giữ K đủ tới biên có hợp đồng tổng hợp rõ. Bỏ item sớm có thể gộp A/B, trong khi B bị delete và A đổi kênh; số tiền sau đó không còn giải thích theo chứng từ được.

### 9.2. Missing trong FULL không tự là DELETE

Trong các kịch bản snapshot được SAP mô tả, Snapshot Support liên quan việc nhận biết dòng biến mất và tạo thay đổi tiếp theo. Tài liệu yêu cầu tập đầy đủ hoặc cùng giá trị lọc nhất quán; đổi filter có thể tạo ảnh đảo không phù hợp. Không dùng partition chưa đến làm bằng chứng xóa. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Ví dụ độc lập, không cộng vào CHAIN-006: baseline A=100, B=50; tập mới chỉ có A=120. Nếu đó là FULL đầy đủ cùng scope, có cơ sở nghiệp vụ đánh giá B vắng theo cấu hình hỗ trợ. Nếu đó chỉ là partition của A, còn B=50 chưa đến, trạng thái đầy đủ được xác minh sau đó có tổng 170. Kết luận tổng 120 và B đã xóa từ tập thiếu là sai. Giữ HOLD completeness, không dùng absence thay event DELETE.

Main case có DELETE tường minh e102/e107 và không mô phỏng Snapshot Support. Nhắc snapshot ở đây là phân biệt bằng chứng, không yêu cầu bật thêm tính năng vào kiến trúc.

### 9.3. Không tự phục hồi bằng cách xóa log hoặc request

Tài liệu quản trị SAP phân biệt Standard và Data Mart, quan hệ load/activation và phụ thuộc các đích delta khi đánh giá request đã xử lý. Với Standard dùng Write Change Log và điều kiện phù hợp, rollback request cũ liên quan request mới hơn; tùy chọn Activate Request by Request còn ảnh hưởng khả năng rollback/xóa theo từng request. Không mặc định một load request luôn tương ứng một change-log request. Data Mart sau compression không có cùng khả năng chi tiết theo request. Dọn change log cũng ảnh hưởng bằng chứng cho truyền tiếp hoặc phục hồi. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Kết quả consumer lệch không cấp quyền xóa log, rollback hoặc gửi lại dữ liệu. Đầu ra của bài là quyết định yêu cầu bằng chứng và phạm vi đánh giá. Nếu lớp trung gian đúng nhưng đích sau lệch, cần biên bản phụ thuộc/cut và người có quyền chọn phương án; không suy ra lệnh thao tác từ oracle.

## 10. Giới hạn release, runtime và bằng chứng vận hành

Tài liệu về khởi tạo và cập nhật ODP_SAP gắn delta với trạng thái tiêu thụ và đặc tính DataSource. Nội dung đó giải thích vì sao phải ghi ngữ cảnh initialization/consumer; không có nghĩa event e101 và cursor 100 là những trường SAP sẵn có. [SAP Learning: Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap)

Một hồ sơ kiểm chứng thực cần phân biệt các tầng sau:

| Loại evidence | Bài đã có | Cần bổ sung khi có môi trường được phép |
|---|---|---|
| Logic fixture | Snapshot/manifest/nhóm độc lập và oracle 69 checks | Không dùng nó thay runtime |
| Product applicability | Link SAP chính thức, giải thích giới hạn | Đúng release/provider/object/cấu hình hiện hữu |
| Source completeness | Giả định đầy đủ của SYN_SCOPE_006 | Manifest/source snapshot và giới hạn truy cập đã xác minh |
| Mapping equivalence | AFTER/DELETE, đóng góp logic đã chốt | Kiểu/precision/rounding/rule thực và bộ đối chiếu |
| Execution and visibility | Không chạy thật | Evidence load/activation/extraction/Query đúng cut |
| Replay durability | Seen Map trong một phiên bộ nhớ | Recovery, retention, đồng thời và checkpoint theo hợp đồng thực |
| Authorization | Chưa kiểm quyền hệ thống | Quyền đọc artifact, phạm vi xem và phê duyệt thao tác nếu được giao |

Không lưu dữ liệu thật nhiều hơn cần thiết chỉ vì muốn đủ evidence. K, payload cũ và nhật ký có thể mang thông tin nhạy cảm; phạm vi người xem và vòng đời được phê duyệt phải đi cùng yêu cầu truy vết. Bài không thay quyền hoặc retention của ai.

Ngay cả khi code bộ nhớ xử lý đúng chín receipt, nó chưa kiểm song song, crash giữa ghi group và ghi seen, rollback, thời điểm chốt snapshot, khả năng đọc lịch sử hoặc độ trễ. Không viết “đảm bảo exactly-once SAP” trong phiếu bàn giao. Chỉ ghi “các ca nhận lại của hàm lab giữ nguyên business core”.

## 11. Sản phẩm mẫu: hồ sơ đối chiếu đầu-cuối CHAIN-006-v1

Nhóm tài chính cần trạng thái chi tiết và tổng theo kênh tại cut107. Nhóm vận hành đưa hai artifact: FIN đang104 và OPS đang107. Không có metadata hoặc runtime SAP thật trong gói được cấp. Người rà soát dùng đúng SRC100, bảy event, hai expected snapshot và manifest ở mục4–5 để ghi hồ sơ sau; không suy cut từ tên request.

### 11.1. Hồ sơ đã điền và quyết định theo biên

| Trường bàn giao | Nội dung của CHAIN-006-v1 | Bằng chứng hoặc quyết định |
|---|---|---|
| Phạm vi bất biến | SYN_SCOPE_006, stream SYN_STREAM_006, rule T1; hai source và namespace trong danh mục K | Không lọc ONLINE trước khi dựng current; không mở rộng scope khi đối chiếu |
| Baseline | SRC100, 7 K, VND155000 và USD10000 cent | Literal nguồn và tập K độc lập, không lấy output consumer làm chuẩn |
| Chuyển thay đổi | AFTER toàn payload hoặc DELETE bằng K; seq101–107, rev theo K | LOAD-A/B có9 receipt=7 applied+2 duplicate; xung đột E bị chặn |
| Current chi tiết | CUR104 có7 K/VND220000/USD8000 cent; CUR107 có6 K/VND225000/USD8000 cent | Full-row khớp literal104/107; B/F vắng107, A ở ONLINE, H có riêng |
| Cầu nối thay đổi | 11 contribution; net VND+70000, USD−2000 cent, thành viên−1 | Manifest từng cid/E/K/rev/side/channel khớp; SRC100 cộng ledger khớp current và G |
| FIN | Cut104, seen6 cid, 6 G, VND220000/USD8000 cent | PASS_AT_CUT104; HOLD_LAG_EVIDENCE cho yêu cầu107 vì chưa nhận105–107 |
| OPS | Cut107, seen11 cid, 5 G, VND225000/USD8000 cent | PASS_AT_CUT107 trong fixture; repack giữ core, receipt11→22 và duplicate0→11 |
| Ngoại lệ đủ chứng cứ sai | A+1000/H−1000 giữ mọi tổng nhóm nhưng payload khác | FAIL_DETAIL; giữ hai K và hai giá trị sai, không sửa expected |
| Bằng chứng ngoài lab | Provider/release, quyền đọc, load/activation, durability, Query và hiệu năng | NOT_VERIFIED hoặc NOT_EXECUTED; không có phê duyệt vận hành hay phát hành thật |

Kết luận bàn giao có thể ghi: **“CHAIN-006-v1 đạt đối chiếu logic cho current104/current107 và OPS107; FIN chỉ đạt104, còn HOLD yêu cầu107. Tập chứng từ, contribution và nhóm khớp expected riêng; replay đã thử trong bộ nhớ không tăng business core. Tính đầy đủ nguồn thật, quyền, metadata và runtime SAP chưa được chứng minh.”** Không gộp hai consumer thành một cờ hoàn thành chung.

### 11.2. Vì sao chọn cách thiết kế này?

1. **Tách cửa sổ consumer khỏi mốc nguồn.** FIN104 có thể đúng mà chưa đủ mới; ma trận riêng không biến độ trễ thành lỗi mapping, cũng không nâng PASS104 lên PASS107.
2. **Giữ ảnh cũ trước khi thay current.** e105 cần STORE để loại120000 rồi ONLINE để thêm120000; dùng lookup hiện tại cho cả hai phía làm tiền đúng nhưng phân loại sai.
3. **Giữ thành viên và danh tính cạnh số tiền.** e107 bỏ F0 không đổi tiền; count/K/coverage bắt lỗi mà SUM không thấy. A/H còn cho thấy count và tổng nhóm đều chưa bao trùm payload.
4. **Dùng expected độc lập tại hai grain.** Snapshot chi tiết xác nhận từng K/rev/payload; bảng G xác nhận phép tổng hợp và cut. Không lấy tổng hợp từ chính ứng viên sai làm chuẩn tự chứng minh.
5. **Tách receipt khỏi hiệu ứng và giới hạn của phép thử.** OPS được ghi nhận11 receipt mới của repack nhưng không cộng lại11 contribution. Seen Map chỉ chứng minh hàm lab, không bảo đảm recovery sau crash hoặc retention SAP.

### 11.3. Ngoại lệ và tiêu chí Given–When–Then

Nếu FIN yêu cầu107 nhưng chỉ có packet101–104, giữ HOLD và ghi cửa sổ thiếu, không mượn watermark107 của source. Nếu packet giao lại đổi e101:R thành−100001, ghi CONTRIBUTION_CONFLICT và input FIN/OPS bất biến; không chọn bản đến sau. Nếu artifact FULL chỉ chứa A120 nhưng chưa có partition B50, giữ HOLD completeness thay vì suy xóa B hoặc nhận tổng120 là đủ. Cả ba nhánh là quyết định trên evidence tổng hợp, không phải lệnh retry, đổi filter hoặc rollback.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | SRC100 và LOAD-A/B đúng T1/SYN_SCOPE_006 | Phân loại rồi dựng current trong bộ nhớ | 9receipt=7applied+2duplicate; CUR104/107 đúng7/6 K và mọi payload độc lập |
| AC2 | A rev2 STORE120000 và e105 rev3 ONLINE120000 | So manifest ảnh loại/thêm | Có e105:R/STORE/−120000/−1 và e105:A/ONLINE/+120000/+1; tiền net0 không làm mất chuyển nhóm |
| AC3 | B−20000, F0 và hai DELETE hợp lệ | So current, manifest và count theo cut | B/F vắng107; e102:R có+20000, e107:R có0 và count−1; tiền khớp không thay kiểm existence |
| AC4 | FIN cut104 và OPS cut107, yêu cầu latest107 | So mỗi consumer với chuẩn cùng cut rồi đánh readiness | FIN PASS104/HOLD107; OPS PASS107; không dùng nguồn107 làm bằng chứng FIN đã nhận |
| AC5 | OPS107 và packet repack đủ11 cid cùng payload; nhánh riêng có conflict | Nhận packet trên bản sao | Repack receipt22/duplicate11/core bất biến; conflict bị từ chối, input nguyên vẹn |
| AC6 | Candidate A+1000/H−1000 cùng G hoặc thiếu partition FULL | Rà full-row và completeness | Offset FAIL_DETAIL dù tổng/nhóm khớp; FULL thiếu HOLD; không sửa expected hoặc công bố SAP đã kiểm |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế trong fixture | Cách sửa ở hồ sơ và phép kiểm |
|---|---|---|
| Gọi9 receipt là9 event mới | Replay e102/e105 bị nhận thành nghiệp vụ hoặc tiền mới | Đối chiếu E/chữ ký:9=7 applied+2 duplicate, giữ audit riêng |
| Cộng AFTER120000 vào A100000 | A thành220000 ngay e101 dù expected120000 | Chốt AFTER là thay payload; so K/rev/payload sau từng cut |
| Dùng channel ONLINE cho cả e105:R/A | Currency net0 che STORE thừa120000/ONLINE thiếu120000 | Giữ payload cũ rev2 cho REMOVE và payload mới rev3 cho ADD |
| Loại B âm bằng một delta âm lần nữa | e102:R thành−20000 thay+20000, VND lệch40000 | Tách dấu nghiệp vụ khỏi dấu side; kiểm manifest literal từng contribution |
| Bỏ contribution bằng0 | e107 mất dù tiền không đổi; coverage hoặc count sai | Giữ e107:R/count−1/amount0, so seq và K vắng ở107 |
| Dùng cut107 của source cho cả FIN | FIN được gắn latest dù vẫn220000 và nhóm104 | Ghi cut/seen của từng consumer; PASS104 tách HOLD107 |
| Chỉ so tổng và G | A+1000/H−1000 cùng ONLINE vẫn qua mọi bucket | So toàn K/rev/payload với expected độc lập, ghi changed A/H |
| Coi FULL thiếu hoặc PASS lab là đủ quyền phục hồi | Dễ suy xóa B50 hoặc xóa log ngoài evidence được cấp | HOLD completeness/applicability; tách Standard có log và dependencies, không tự retry/rollback |

## Bài thực hành

### Bài 1. Lập ma trận evidence cho hai consumer

Đầu vào: các bảng nguồn, manifest và thông tin FIN cut 104/OPS cut 107. Viết sáu dòng mô tả nguồn, selection, Transformation, current, ledger và consumer. Mỗi dòng nêu artifact kiểm được và điều chưa chứng minh. Không đề xuất chạy DTP hoặc truy vấn SAP.

Đầu ra: bảng sáu biên/ảnh, phân biệt receipt, event, current K, contribution và G; hai kết luận riêng cho FIN và OPS.

### Bài 2. Tự tính current và net

Đầu vào: SRC100 và e101–e107 đúng thứ tự; chưa xét nhận lại. Tính current tại 104/107, tổng theo currency và số K từng xuất hiện. Giải thích riêng delete B âm và delete F zero.

Đầu ra: hai dòng kiểm soát có cut, count, VND, USD-cent; danh sách K vắng ở 107 và phương trình baseline cộng net.

### Bài 3. Viết manifest e105 và e107

Đầu vào: A trước e105 là rev 2/120000 VND/STORE; e105 mang rev 3/120000 VND/ONLINE. F trước e107 là rev 1/0 VND/ONLINE, e107 là DELETE rev 2. Viết đủ contribution, E, side, sourceRev, K/G, countDelta và amountDelta. Sau đó giải thích SUM theo currency có phát hiện mất mỗi event này không.

Đầu ra: bảng ba dòng và phán quyết cho hai ca âm độc lập; không lấy channel mới áp lên ảnh loại.

### Bài 4. Nhận lại và đóng gói lại

Đầu vào: LOAD-A/LOAD-B như bảng 4.4; OPS đã nhận đủ 11 contribution một lần rồi nhận lại packet 101–107 đủ 11 cid/payload. Tính receipt/applied/duplicate ở nguồn và receipt/seen/duplicate/cut ở OPS. Nếu packet mới đổi amount của e101:R từ−100000 thành −100001, kết luận gì?

Đầu ra: bảng hai đối tượng và phản ứng conflict; chỉ rõ số nào được tăng, số nào không. Request mới không đồng nghĩa event mới.

### Bài 5. Tổng, nhóm và payload

Đầu vào: snapshot 107 chuẩn; một candidate đổi A+1000, H−1000. Candidate khác bỏ F zero khỏi snapshot 104. Với mỗi ca tính count, tổng currency, kiểm nhóm và kiểm full-row. Giữ hai ca độc lập, không xóa thêm F ở 107 vì F đã vắng trong chuẩn đó.

Đầu ra: bảng hai hàng chỉ rõ phép kiểm qua/không qua và lý do; nêu K sai thay vì chỉ ghi “lệch tiền”.

### Bài 6. FIN chưa tới latest

Đầu vào: FIN đúng104, trong khi yêu cầu báo cáo là 107. Xác định chênh lệch theo G và currency. Người gửi đề nghị sửa expected để FIN PASS latest vì tổng chỉ thiếu 5000. Viết câu trả lời tối đa sáu câu, phân biệt PASS_AT_CUT104 và HOLD latest.

Đầu ra: ít nhất ba nhóm biến động/số thành viên cần xét và cách ghi độ trễ; không đề xuất xóa log nạp lại.

### Bài 7. Coverage và filter

Đầu vào: bỏ e107:R khỏi packet 105–107 và cập nhật ids khớp rows còn lại nhưng giữ to107. Dự đoán cổng chặn trong oracle. Sau đó xét đề xuất chỉ chọn AFTER có channel ONLINE, còn DELETE không có channel thì bỏ. Nêu điều bị mất và evidence cần có để thiết kế phạm vi ONLINE.

Đầu ra: mã lỗi lab, một giới hạn của manifest và ít nhất bốn thành phần hợp đồng filter/cut cần xác minh. Không coi complete=true tự là chứng nhận nguồn thật.

### Bài 8. Soạn phiếu bàn giao

Đầu vào: toàn bộ kết quả 69 checks, các expected và giới hạn đã kê; không có metadata/quyền/runtime SAP thật. Viết phiếu tối đa 14 dòng với ID phạm vi, baseline, rule, ảnh nguồn, K, mốc current, manifest, hai consumer, replay, phán quyết và evidence còn thiếu.

Đầu ra: phiếu có số liệu cụ thể và ít nhất một dòng HOLD; không ký thay người phê duyệt hoặc ghi đã chạy SAP.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và giải thích cho tám bài thực hành</summary>

### Đáp án 1

| Biên/ảnh | Artifact kiểm được trong lab | Điều chưa chứng minh |
|---|---|---|
| Nguồn | SRC100 và bảy E, scope/cut/seq giả lập | Provider thật đã công bố đủ thay đổi |
| Selection | Tập K/E giữ đúng source/client/company được giao | Filter thực và quyền truy cập nguồn |
| Transformation | K, mode, dấu, channel và rule T1 ở từng ảnh | Đã ghi đích hoặc tương đương runtime SAP |
| Current | Full-row CUR104/107 và rev/tombstone đúng cut | Activation, độ bền hoặc concurrent update thật |
| Ledger | 11 contribution đúng K/rev/side/nhóm cũ/mới | Cấu trúc/vòng đời change log vật lý |
| Consumer | FIN/OPS có G, seen và cut độc lập | Quyền xem Query hoặc consumer đã tự tới latest |

Receipt9 khác event7, current107=6, ledger11 và G107=5. FIN PASS_AT_CUT104 nhưng HOLD yêu cầu107; OPS PASS_AT_CUT107 trong logic lab. Tính đầy đủ nguồn thật, quyền, runtime và độ bền chưa kiểm. Bảng giữ các câu hỏi khác nhau thay vì dùng một số đếm hoặc cờ PASS cho cả chuỗi.

### Đáp án 2

C104=(7 K;220000 VND;8000 USD-cent), C107=(6 K;225000 VND;8000 USD-cent), ever K=8. B/F vắng107, H mới có; A,C,D,E,G,H hiện hữu. Loại B−20000 làm VND tăng 20000; loại F0 giảm count một mà tiền không đổi. Baseline VND 155000+net 70000=225000; USD 10000−2000=8000 cent. Count 7+net(−1)=6. e105 không đổi tiền không cho phép bỏ chuyển STORE→ONLINE.

### Đáp án 3

| cid | side/sourceRev | K | G với channel đúng | countDelta | amountDelta |
|---|---|---|---|---:|---:|
| e105:R | R/2 | K của A | S1/100/1000/VND/STORE | -1 | -120000 |
| e105:A | A/3 | K của A | S1/100/1000/VND/ONLINE | 1 | 120000 |
| e107:R | R/1 | K của F | S1/100/1000/VND/ONLINE | -1 | 0 |

Mất cặp e105 thì SUM currency đúng nhưng A ở STORE, nhóm STORE/ONLINE sai. Mất e107 thì SUM currency đúng nhưng F0 còn lại, count ONLINE thừa 1. Main oracle còn chặn thiếu seq 107 bằng CONSUMER_COVERAGE trước khi chấp thuận snapshot.

### Đáp án 4

| Đối tượng | Receipt | New/applied hoặc seen | Duplicate | Cut/state |
|---|---:|---:|---:|---|
| Nguồn sau LOAD-A/B | 9 | 7 applied | 2 | current107=6 K |
| OPS trước nhận lại log | 11 | 11 seen cid | 0 | cut 107 |
| OPS sau nhận lại log | 22 | 11 seen cid | 11 | core giữ nguyên cut 107/nhóm |

Packet cùng cid khác payload trả CONTRIBUTION_CONFLICT và không sửa input OPS. Request name khác nhau nhưng cùng cid/payload không phải tiền mới. Nhánh source e108 độc lập cho thấy event mới cùng payload có thể APPLIED mà tiền không tăng; không gộp nó vào main case.

### Đáp án 5

| Candidate độc lập | Count và tổng currency | Kiểm G | Kiểm full-row/phán quyết |
|---|---|---|---|
| A+1000/H−1000 tại107 | Vẫn6 K/VND225000/USD8000 cent, đều qua | Mọi count/SUM qua vì A/H cùng ONLINE/S1/100/1000/VND | Changed A/H=2: A121000 thay120000, H24000 thay25000; FAIL |
| Bỏ F0 tại104 | Còn6 K thay7; VND220000/USD8000 cent vẫn qua | ONLINE S1/100/1000 giảm count2→1; sum25000 không đổi | Missing K_F=1; count/full-row FAIL |

Hai ca độc lập; “bỏ F ở107” không tạo biến thể vì chuẩn107 đã xóa F. Giữ đúng cut giúp không dùng một ca âm không thay đổi dữ liệu để kết luận bộ kiểm đã phát hiện lỗi.

### Đáp án 6

Từ FIN104 tới 107: STORE/S1/100/1000/VND cần −120000 và −1 thành viên; ONLINE cùng namespace cần +120000 từ A đồng thời xóa F0, nên net count 0 và net amount+120000; B2B/S1/100/2000/VND cần +5000 và net count 0. USD EXPORT không đổi. Chênh VND chỉ 5000 nhưng còn tác động phân loại120000 và K_F. Có thể viết: “FIN đúng với cut 104, không phải cut 107. Giữ PASS_AT_CUT104 và HOLD cho latest vì cửa sổ 105–107 chưa nhận. Không sửa expected để bỏ chênh lệch. Giữ manifest thay đổi và evidence cut consumer cho hồ sơ.”

### Đáp án 7

CONSUMER_COVERAGE vì seq mới chỉ 105/106 không phủ tới 107. Header ids khớp rows ngăn thiếu cid theo manifest nhưng không tự chứng minh manifest nguồn đầy đủ. Filter ONLINE của AFTER có thể không giải thích dòng rời phạm vi và delete key-only, nhất là F0. Hồ sơ cần namespace/grain, baseline cùng scope, điều kiện vào/rời tập, cơ chế delete và ảnh cũ, cut/cursor riêng, rule version và expected độc lập. Nếu FULL chỉ có A120 mà partition B50 chưa tới, không gọi B đã xóa.

### Đáp án 8

Một phiếu đủ ý, các mã đều giả lập:

```text
Case CHAIN-006-v1; scope SYN_SCOPE_006; rule T1; stream SYN_STREAM_006.
Baseline SRC100: 7 K, VND155000/USD10000 cent; đầy đủ là giả định lab.
K=[source,client,company,year,ledger,document,item], primitive strings.
Source contract: AFTER toàn payload/DELETE bằng K, sequence101–107 và rev.
Receipts9=7applied+2duplicate; cùng E khác payload bị chặn.
CUR104=7 K,VND220000/USD8000cent; CUR107=6 K,VND225000/USD8000cent.
LOG101–107 đủ11contribution, từng K/rev/side/channel/dấu khớp literal.
Baseline+ledger khớp current/G; e105 chuyển kênh, e107 xóa zero.
FIN cut104: 6 cid, PASS_AT_CUT104, HOLD yêu cầu latest107.
OPS cut107: 11cid/5G, PASS_AT_CUT107 trong fixture.
OPS repack: receipts11→22,duplicate0→11,core không đổi.
Full-row phát hiện bù trừ A/H dù count và mọi SUM nhóm vẫn khớp.
69 checks chỉ kiểm logic bộ nhớ; quyền/provider/release/runtime chưa xác minh.
Không kết nối, load, activation, thay cấu hình, rollback hoặc publish thật.
```

Kết luận bàn giao: delta đúng không phải một cờ thuộc DTP, mà là quan hệ kiểm được giữa nguồn, ảnh được chọn, quy tắc biến đổi, trạng thái chi tiết và consumer đúng cut. CHAIN-006 minh họa bằng expected độc lập và phản chứng; các kết quả không thay chứng nhận môi trường SAP thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khai báo nguồn có Delta chưa xác định phép cập nhật thích hợp cho amount ở đích?
2. Nếu source đã tới107, cần artifact nào trước khi gọi FIN đã sẵn sàng107?
3. Một nhóm count0/sum0 khác gì nhóm count2/sum0 khi chuẩn hóa báo cáo trong lab?
4. Giữ mỗi amountDelta mà bỏ sourceRev và channel cũ làm mất loại bằng chứng nào?
5. Cùng payload nhưng E/rev mới có luôn là replay không? Điều gì không được suy sang change log SAP?
6. Vì sao packet có complete=true, ids khớp rows vẫn chưa tự chứng minh toàn bộ nguồn thật đầy đủ?
7. Khi consumer lệch, kết quả oracle có cho phép xóa change log hoặc rollback một load request không?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Delta còn có mode, serialization và hợp đồng đích. AFTER120000 là trạng thái mới, additive là chênh lệch; dùng cùng phép cộng cho hai ý nghĩa làm sai dù field name giống nhau. Phải xác minh đúng provider/release và update behavior.
2. Cần cut/seen, membership hoặc manifest cửa sổ105–107 và snapshot G được đối chiếu của chính FIN, không chỉ mốc source hoặc OPS. Với gói hiện có chỉ kết luận FIN PASS104, HOLD latest107.
3. Count0/sum0 không còn thành viên nên quy ước lab bỏ nhóm; count2/sum0 vẫn có hai đóng góp bù nhau nên phải giữ. Dùng zero suppression như bằng chứng xóa làm mất sự tồn tại của dữ liệu.
4. Không chứng minh được ảnh loại thuộc đúng phiên bản và nhóm cũ; e105 có thể loại ONLINE thay STORE trong khi net currency vẫn0. Giữ K/rev/side/nhóm/dấu và manifest độc lập để định vị sai ở biên current→ledger.
5. Không. Nhánh e108 có danh tính và version mới được APPLIED dù tiền không đổi. Lab phát REMOVE/ADD cho nhánh đó nhưng không chứng minh mọi cấu hình SAP đều phát hai dòng vật lý cho no-op.
6. Các trường header và rows có thể cùng thiếu dữ liệu chưa được công bố; chúng chỉ nhất quán với nhau. Nguồn độc lập về scope/cut/partition và giới hạn quyền mới giúp chứng minh completeness; không dùng một boolean thay evidence.
7. Không. PASS hoặc FAIL chỉ thuộc phép kiểm được cấp. Phục hồi cần quyền, cấu hình Standard Write Change Log/Activate Request by Request phù hợp, retention và dependencies được xác minh; không hứa Data Mart sau compression có khả năng tương đương.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi CHAIN-006-v1, SYN_SCOPE_006/T1, K bảy chiều và vai trò riêng của E/cid/receipt/cut/rev.
- [ ] AFTER toàn payload và DELETE bằng K được chốt; mode/thứ tự/schema không bị suy từ nhãn Delta chung.
- [ ] SRC100 độc lập có7 K/VND155000/USD10000 cent; namespace và F0 giữ nguyên trước đánh giá.
- [ ] Chín receipt giải trình đủ7 applied/2 duplicate; E xung đột không được lấy bản đến cuối.
- [ ] CUR104/107 khớp từng K/rev/currency/amount/channel với literal, lần lượt7/6 current và8 ever K.
- [ ] VND220000/225000 và USD8000/8000 cent giữ riêng theo cut; net ledger không bị gọi là current.
- [ ] Manifest đủ11 cid đúng K/E/seq/rev/side/nhóm/dấu; e105 loại STORE/thêm ONLINE và e107 zero có count−1.
- [ ] Baseline cộng ledger khớp G104/G107, lần lượt6/5 nhóm; nhóm sum0 có thành viên không bị xóa ngầm.
- [ ] FIN104 có6 seen cid và PASS104/HOLD107; OPS107 có11 seen cid/PASS107, không chia sẻ cut bằng giả định.
- [ ] Repack OPS tăng receipt11→22/duplicate0→11 mà core bất biến; các ca conflict/gap/coverage lỗi giữ input nguyên vẹn trong hàm lab.
- [ ] Full-row bắt A/H bù trừ dù tổng nhóm khớp; FULL thiếu partition không thành DELETE và filter ONLINE có hợp đồng vào/ra riêng.
- [ ] Bàn giao tách PASS logic khỏi provider/release/quyền/runtime/độ bền chưa kiểm; không có kết nối, load, reset, xóa log, rollback hoặc publish thật.

## Tài liệu tham khảo

Các trang dưới đây là nguồn SAP chính thức cho khái niệm sản phẩm, được kiểm tra khi soạn. Chúng có thể cập nhật; tên course hoặc đường dẫn không đóng băng release landscape. Fixture, K, E, C, scope, cid, cursor, mode REMOVE/ADD và các con số là thiết kế riêng của bài, không phải dữ liệu hoặc kết quả chạy SAP.

1. [Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): vai trò Transformation/DTP và trạng thái delta theo biên.
2. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): record mode, serialization và tương thích cập nhật.
3. [Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): phân biệt load/activation/current/change log.
4. [Working with ODP Context — CDS view based extraction](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-odp-context-cds-view-based-extraction_f01df9a0-0e79-4d76-be38-d2cfac4dde42): phương thức delta và phạm vi cơ chế nguồn.
5. [Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): snapshot, change log và yêu cầu nhất quán/đầy đủ.
6. [Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): load/activation, Standard/Data Mart và phụ thuộc phục hồi.
7. [Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap): ngữ cảnh initialization/cập nhật và đặc tính nguồn, không phải protocol oracle.
