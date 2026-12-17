# Thiết kế nạp lại có khóa để không nhân bản chứng từ

> **Trọng tâm bài học:** thiết kế lần nạp bù và lần chạy lại sao cho từng dòng chứng từ SAP chỉ có một biểu diễn hợp lệ trong bảng hiện trạng, nhưng vẫn giữ đủ dấu vết các lần giao nhận. **Nguyên tắc cốt lõi:** chạy lại không đổi kết quả không đồng nghĩa kết quả đã đầy đủ; phải chứng minh đồng thời đúng khóa, đúng giá trị, đủ từng lượt, đúng dấu và đúng quyền trước khi công bố.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn khóa dòng nghiệp vụ, khóa giao nhận và phiên công bố theo ba mục đích khác nhau.
2. Thiết kế nạp lại theo ngữ nghĩa bản ảnh hoặc sự kiện mà không cộng lặp số tiền.
3. Phân biệt giao lại cùng dòng, hai dòng hợp lệ có cùng số tiền và chứng từ đảo có khóa riêng.
4. Tái hiện quá trình sửa L2, khôi phục L3 và chạy lại bằng tập chứng từ DT-06.
5. Lập cổng nghiệm thu về độ đầy đủ, replay, xung đột, quyền và mốc hoàn tất có thể truy vết.

## 1. Nạp lại giải quyết điều gì và không giải quyết điều gì?

Một tác vụ nhận dữ liệu có thể dừng sau khi đích đã ghi một phần nhưng trước khi bộ điều phối nhận được xác nhận. Người vận hành nhìn thấy lỗi, bấm chạy lại và nhận cùng những dòng ấy lần nữa. Nếu đích chỉ nối thêm, báo cáo có thêm tiền mặc dù hệ thống nguồn không có giao dịch mới.

Một tình huống khác khó hơn: tác vụ chạy lại không sinh thêm dòng, tổng tiền không đổi, nhưng một lượt bị bỏ qua vẫn chưa được phục hồi. Kết quả ổn định mà sai. Vì thế bài này tách hai câu hỏi:

- **Chống nhân bản:** khi một dữ kiện đã có được giao lại, hiện trạng có bị cộng thêm không?
- **Đảm bảo đầy đủ:** những dữ kiện cần có ở mốc đối chiếu đã thật sự đi qua đường thu nhận và tới đích chưa?

Câu trả lời thứ nhất không thay thế câu thứ hai. `COUNT(*)` không tăng sau replay là tín hiệu tốt, nhưng không chứng minh đủ chứng từ. Một tổng đúng cũng không chứng minh đủ khóa, vì dòng dương và âm có thể bù nhau.

Trong bài, **tính lặp an toàn** là thuộc tính của kết quả nghiệp vụ: áp dụng lại cùng đầu vào, cùng phiên quy tắc và cùng ngữ cảnh không làm thay đổi bảng hiện trạng đã đúng. Đây là yêu cầu thiết kế và kiểm thử, không phải lời cam kết mọi connector SAP đều giao đúng một lần.

Phạm vi là đường phân tích từ chứng từ tới dữ liệu báo cáo. Không tạo, sửa hoặc đảo bút toán trên hệ thống SAP thật. Những câu “sửa”, “ghi”, “commit” trong thuật toán dưới đây nói về các bảng đích học tập hoặc hành vi cần được nhóm triển khai hiện thực bằng công cụ được hỗ trợ. Không dùng nạp bù để sửa số tiền nguồn cho khớp báo cáo.

### 1.1. Ba lớp không được cộng chung

| Lớp | Một dòng đại diện cho điều gì? | Có thể có nhiều bản giao cùng chứng từ không? | Dùng trực tiếp để SUM doanh thu không? |
|---|---|---|---|
| Vùng nhận thô | Một lần nhận bản ghi từ một lô hoặc request | Có, nếu giữ log mọi lần nhận | Không, trừ khi mô hình sự kiện riêng đã giải nghĩa đầy đủ |
| Bảng hiện trạng dòng | Trạng thái hợp lệ của một khóa dòng theo contract | Không có hai bản active cho cùng khóa | Có, sau lọc nghiệp vụ, quyền và cổng đầy đủ |
| Phiên công bố | Một tập hiện trạng tại biên đã kiểm chứng | Có cùng khóa ở nhiều phiên | Chỉ SUM trong đúng một phiên; không cộng các phiên |

Nếu log nhận có tám dòng sau hai lần giao bốn chứng từ, điều đó chưa phải lỗi. Nếu bảng hiện trạng có tám dòng active và báo cáo tăng gấp đôi, đó là lỗi. Phải nhìn đúng lớp trước khi kết luận “dữ liệu trùng”.

### 1.2. Điều kiện đầu vào phải được giữ khi chạy lại

Một lượt nạp lại cần chỉ rõ nguồn, object, đường giao tiếp, loại bản ghi, phạm vi, biên dữ liệu, schema và quy tắc ánh xạ. Nếu sửa filter giữa hai lượt, lượt thứ hai không còn là phép thử replay nguyên trạng. Nếu thay nguồn từ bản ảnh đầy đủ sang delta cộng dồn mà vẫn giữ cùng thuật toán đích, việc dùng cùng khóa cũng không cứu được kết quả.

Hồ sơ phải ghi riêng:

```text
ContractVersion   = DT06-RELOAD-V1
BusinessScope     = S1 / ledger 0L / kỳ 06-2026 / VND
ComparisonBoundary= 30-06-2026 18:00, múi giờ Việt Nam
InputSemantics    = bản ảnh dòng có dấu của fixture
TargetSemantics   = một dòng hiện trạng cho mỗi khóa chứng từ
PublicationPolicy = chỉ công bố sau khi L1, L2, L3 được đối chiếu đủ
```

Các nhãn ở đây do bài đặt, không phải tên tham số hay record mode chuẩn của SAP. Với nguồn thực, cần thay bằng metadata và bằng chứng của tuyến đã chọn.

## 2. Chọn khóa theo hạt dữ liệu, không theo số tiền

### 2.1. Khóa dòng nghiệp vụ của ca DT-06

Khóa đã chốt trong bộ thực hành là:

```text
K = (SourceSystem, CompanyCode, FiscalYear,
     AccountingDocument, LineItem)
```

Mọi dòng của fixture thuộc hệ thống `S1`, năm tài chính `2026`, sổ `0L`. Khi lưu bảng dùng chung nhiều sổ, phải xác định hạt nguồn và bổ sung ledger hoặc định danh dòng tương ứng nếu cần; không suy rằng bộ khóa rút gọn của fixture luôn đủ cho mọi CDS. Trong bài, sổ đã cố định và là điều kiện contract, không được lén gộp thêm sổ khác.

Giữ mã chứng từ và mã dòng dưới kiểu phù hợp metadata nguồn. Không ép sang số rồi làm mất số 0 đầu; không nối các thành phần khóa bằng chuỗi thiếu phân cách và quy tắc escape. Khóa ghép có kiểu rõ ràng dễ kiểm tra hơn một chuỗi “trông có vẻ duy nhất”.

`CompanyCode`, `FiscalYear` và `SourceSystem` không phải cột mô tả có thể bỏ khi “chỉ đọc một báo cáo”. Chúng là phần danh tính. Khi mở rộng phạm vi, cùng số chứng từ và dòng có thể xuất hiện ở công ty, năm hoặc hệ thống khác.

| Cách chọn sai | Lý do có vẻ hợp lý | Lỗi tiềm ẩn | Thiết kế đúng |
|---|---|---|---|
| Chỉ số chứng từ | Hiện bốn số đều khác nhau | Va chạm khi thêm công ty/năm/hệ thống | Dùng đủ khóa nguồn đã xác minh |
| Số tiền và ngày | Muốn nhận diện giao dịch giống nhau | Hai chứng từ hợp lệ cùng tiền bị gộp | Tiền/ngày là dữ liệu, không thay danh tính |
| Tham chiếu `INV-A` | Muốn nối bản đảo với hóa đơn | Dòng gốc và dòng đảo bị coi là một | Tham chiếu dùng truy vết; giữ hai khóa riêng |
| Khóa cộng `RunId` | Muốn lưu mọi lần nhận | Mỗi replay thành dòng active mới | Tách log lần nhận khỏi khóa hiện trạng |
| Hash của tất cả field | Muốn phát hiện thay đổi | Đổi thuộc tính thành khóa mới | Hash payload hỗ trợ so sánh, không thay khóa nghiệp vụ |
| `CompanyCode` đơn lẻ | Báo cáo chỉ cần tổng theo công ty | Không còn truy được từng chứng từ | Giữ hạt dòng, tổng hợp sau |

### 2.2. Dòng đảo là dòng hợp lệ khác khóa

Trong DT-06, `A/61001/10` là dòng gốc `+120`, còn `A/61002/10` là dòng đảo `−120`. Hai khóa cùng thuộc công ty A và có quan hệ tham chiếu, nhưng không phải cùng một dòng được gửi lại.

Nếu lấy tham chiếu hóa đơn làm khóa, bản đảo có thể ghi đè dòng gốc, khiến A còn `−120`. Nếu giữ cả hai rồi thêm quy tắc “đã đảo thì bỏ dòng gốc”, A cũng sai `−120`. Contract của bài là cộng cả hai dòng đã hạch toán theo ngày ghi sổ; tổng A đúng là `120 − 120 = 0` với **hai khóa**.

Dấu âm đã nằm trong số tiền. Không nhân thêm `−1` chỉ vì có cờ hoặc tham chiếu đảo. Chứng từ đảo nghiệp vụ không phải thông báo xóa vật lý của cơ chế delta. Cách biểu diễn reversal, before-image, after-image và delete phải được giải nghĩa theo nguồn thực; không lấy `Amount < 0` làm mã thao tác kỹ thuật.

### 2.3. Khóa giao nhận trả lời một câu hỏi khác

Một request, unit, batch hoặc event có thể chứa nhiều khóa dòng nghiệp vụ. Ngược lại, một khóa nghiệp vụ có thể xuất hiện nhiều lần ở nhiều request do replay hoặc thay đổi hợp lệ.

Hồ sơ nhận cần có định danh do tuyến cung cấp hoặc mapping được thiết kế và kiểm chứng, chẳng hạn:

```text
DeliveryIdentity = (SourceObject, SubscriptionOrGeneration,
                    RequestOrBatch, RecordPosition)
BusinessIdentity = K
PayloadEvidence  = field values / canonical payload digest
```

Đây là mô hình logic để thảo luận. Không tự chế event ID từ giờ nhận rồi tuyên bố đã có exactly-once. Timestamp tải chỉ nói khi nào đích nhìn thấy dữ liệu, không chứng minh bản nào mới hơn ở nguồn. Hai bản ảnh có cùng giờ thay đổi vẫn có thể khác thứ tự có thẩm quyền.

Với nguồn không cung cấp thứ tự hoặc phiên bản đủ tin cậy, cần chọn chiến lược phù hợp: nạp lại snapshot nhất quán, đối chiếu lại nguồn có thẩm quyền hoặc chặn xung đột. Không chọn bản “đến sau thắng” chỉ vì dễ hiện thực.

## 3. Hợp đồng nạp lại: phải chọn ngữ nghĩa trước thuật toán

### 3.1. Bản ảnh dòng và delta cộng dồn không hoán đổi

Bài dùng bản ảnh dòng của chứng từ: nhận `B/62001/10 = +75` nghĩa là hiện trạng của khóa đó có số tiền `75`. Giao lại cùng bản ảnh không tạo thêm `75`.

Nếu nguồn giao một **delta cộng dồn**, cùng số `75` có thể là lượng thay đổi cần cộng vào trạng thái cũ. Khi ấy cần nhận diện sự kiện và quy tắc áp dụng delta riêng. Dùng upsert một dòng delta rồi coi đó là toàn bộ trạng thái sẽ sai; cộng mọi bản ảnh cũng sai.

| Loại đầu vào đã xác minh | Hành vi đích cần thiết kế | Rủi ro khi replay |
|---|---|---|
| Bản ảnh trạng thái của K | Thay đúng trạng thái K, không cộng vào amount cũ | Append hoặc cộng thêm làm tăng tiền |
| Thay đổi cộng dồn có định danh | Áp đúng một hiệu ứng của từng thay đổi hợp lệ | Áp cùng hiệu ứng hai lần làm đổi số dư |
| Full snapshot nhất quán có phạm vi | Thay/đối chiếu đúng phạm vi sau khi xác nhận hoàn chỉnh | Nối thêm ảnh đầy đủ làm nhân dòng; thiếu trang gây xóa nhầm |
| Tombstone/delete hợp lệ | Loại trạng thái của đúng K theo semantics nguồn | Coi bản đảo âm là delete hoặc ảnh cũ làm sống lại dòng đã xóa |
| Bản ghi không rõ loại | Giữ bằng chứng và chặn công bố | Đoán loại từ dấu tiền có thể làm số sai nhưng vẫn “khớp tổng” |

Tài liệu BW về kiểu tổng hợp nêu sự khác nhau giữa after-image và additive delta trong bối cảnh sản phẩm được mô tả. Không biến nguyên tắc này thành công thức chung cho mọi ADSO, DataSource hoặc connection. Cần đọc record mode và cấu hình thực tế của đối tượng đang dùng.

### 3.2. Các điều khoản tối thiểu của DT06-RELOAD-V1

| Điều khoản | Quyết định trong bài | Bằng chứng nghiệm thu |
|---|---|---|
| Đối tượng đích | Bảng hiện trạng dòng, không phải log lần nhận | Một K chỉ có một dòng active |
| Phạm vi nghiệp vụ | S1, sổ 0L, kỳ 06/2026, VND; đơn vị triệu đồng | Không trộn tiền/kỳ/sổ khi kiểm tổng |
| Biên đối chiếu | 18:00 ngày 30/06 theo múi giờ Việt Nam | Oracle nguồn của cùng biên, không lấy số hiện tại bất kỳ |
| Khóa | Năm thành phần K của fixture | Không-null, giữ nguyên định dạng, không va chạm |
| Trạng thái nguồn | Bốn dòng đã ghi sổ như mục 4 | So tập khóa và số tiền từng khóa |
| Replay | Cùng dữ kiện không đổi bảng hiện trạng | Chạy lại L2/L3 và cả L1–L3 vẫn bốn dòng |
| Xung đột | Cùng K/cùng phiên có hai payload khác nhau thì chặn | Không dùng DISTINCT hoặc last-arrival để giấu |
| Công bố | Chưa đủ L2/L3 thì không chứng nhận mốc 18:00 | Nhật ký applied, cổng số liệu và pointer phiên |
| Quyền | U-A/U-B/U-AB/U-0 theo mục 7 | Thử số tổng, chi tiết, filter, export |
| Phục hồi | Dùng cơ chế tuyến hỗ trợ và nhật ký đã giữ | Không tự nâng checkpoint hoặc xóa subscription để “bắt đầu sạch” |

### 3.3. Vì sao dùng staging trước hiện trạng?

Staging là vùng ứng viên đã có định danh lô, schema và phạm vi. Nó cho phép kiểm khóa thiếu, payload xung đột, tính đầy đủ và quyền xử lý trước khi làm thay đổi dữ liệu người dùng nhìn thấy.

Giả sử lần nhận L3 chỉ ghi được `62001/10 = 75` rồi dừng. Nếu từng dòng được công bố ngay, người xem thấy B bằng 75 dù manifest L3 yêu cầu hai dòng/tổng 120. Thiết kế cần một biên commit/công bố phù hợp nền tảng. Nếu nhiều đối tượng hoặc nhiều tầng không cùng transaction, phải có cơ chế quản lý phiên và đối chiếu tương ứng, không chỉ viết chữ “atomic” trong tài liệu.

Staging không tự tạo nhất quán nguồn. Một tập nhiều trang thu ở nhiều thời điểm có thể là ảnh lai. Cần biết biên dữ liệu mà nguồn/consumer bảo đảm. Hạn chế này phải được ghi và kiểm chứng, không chữa bằng cách khử trùng sau cùng.

```mermaid
flowchart TD
    A["Nhận lô có định danh và contract"] --> B["Giữ dấu vết giao nhận"]
    B --> C["Kiểm schema, khóa và phạm vi"]
    C --> D{"Payload/phiên có xung đột?"}
    D -->|Có| E["Giữ bằng chứng, chặn công bố"]
    D -->|Không| F["Giải nghĩa bản ảnh hoặc delta"]
    F --> G["Áp vào trạng thái ứng viên theo K"]
    G --> H["So tập khóa, tiền và từng lượt"]
    H --> I{"Đủ L1, L2, L3 tới biên 18:00?"}
    I -->|Không| E
    I -->|Có| J["Kiểm replay và quyền tiêu thụ"]
    J --> K["Commit theo cơ chế được hỗ trợ"]
    K --> L["Công bố phiên đã kiểm chứng"]
    L --> M["Lưu checkpoint và bằng chứng liên kết"]
```

Thứ tự commit/checkpoint cụ thể do công cụ quản lý phải theo tài liệu và hành vi đã thử. Mục tiêu của sơ đồ là không để “đã nhận” bị nhầm thành “đã áp dụng bền vững và đã đủ để công bố”.

## 4. Ví dụ hoàn chỉnh: nạp bù và chạy lại DT-06

### 4.1. Dữ kiện để tự tính

Kỳ `06/2026`, sổ `0L`, hệ thống `S1`, múi giờ Việt Nam. Mọi dòng dùng VND, số trong bài là **triệu đồng**; không có thuế hay quy đổi tỷ giá. Chỉ tiêu là tổng số tiền có dấu của các dòng doanh thu theo ngày hạch toán. Dấu âm của dòng đảo đã có sẵn.

| Ký hiệu trong bài | Công ty | Chứng từ/dòng | Ngày, giờ ghi sổ | Tham chiếu | Amount | Lượt dự kiến |
|---|---|---|---|---|---:|---|
| K1 | A | 61001/10 | 30/06/2026 16:20 | INV-A | +120 | L1 |
| K2 | A | 61002/10 | 30/06/2026 17:15 | Đảo INV-A | −120 | L2 |
| K3 | B | 62001/10 | 30/06/2026 17:40 | INV-B | +75 | L3 |
| K4 | B | 62002/10 | 30/06/2026 17:50 | INV-B2 | +45 | L3 |

Các ký hiệu K1–K4 chỉ dùng cho diễn giải; khóa lưu thật là đầy đủ năm thành phần. L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng lọc nhầm số âm. L3 đọc sau 17:30 đến hết 18:00 bị bỏ qua khi tác vụ dừng. Trước sửa, đích chỉ có K1.

Những khoảng giờ trên mô tả nhật ký thử đã được cho. Không lấy `PostingTime > lần chạy trước` làm thuật toán delta SAP phổ quát. Nguồn thực có thể cần ODQ, subscription, change position hoặc cơ chế riêng; phải kiểm chứng đúng tuyến.

### 4.2. Oracle tại 18:00

```text
A: K1 + K2       = 120 - 120 =   0
B: K3 + K4       =  75 +  45 = 120
Tổng ròng        =               120
Tổng phần dương  = 120 + 75 +45 = 240
Tổng phần âm     =              -120
Số dòng vật lý   =                 4
Số khóa phân biệt=                 4
```

Không có “dòng doanh thu tổng 120” ở hạt nguồn. Con số 120 chỉ là phép tổng hợp bốn dòng. Nếu đích có một dòng K1 trị giá 120, tổng toàn bộ vẫn bằng oracle nhưng tập khóa thiếu K2/K3/K4; A sai +120 và B sai −120.

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích trừ nguồn | Đích sau nạp bù |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | −120 | 120 |
| Tổng | 4 | 120 | 120 | 0 | 120 |

### 4.3. Tách sửa filter khỏi phục hồi lượt thiếu

**Bước 1: giữ bằng chứng ban đầu.** Ghi quy tắc lọc đã loại K2, trạng thái L2, việc L3 chưa hoàn tất và hiện trạng chỉ có K1. Không ghi đè nhật ký thất bại bằng một dòng “rerun success”. Phiên cũ, nếu đã công bố, phải được nhận diện là thiếu dữ liệu theo mốc 18:00 và xử lý theo quy trình thông báo/công bố lại của tổ chức.

**Bước 2: sửa quy tắc loại số âm.** Quy tắc mới giữ cả bốn dòng đã hạch toán. Không thay K2 thành +120, không tạo dòng điều chỉnh đích −120 không có nguồn, không loại K1 chỉ vì có bản đảo.

**Bước 3: phục hồi L2 theo cơ chế được hỗ trợ.** K2 được đưa vào ứng viên. Lúc này đích có K1/K2, A bằng 0, B chưa có dòng và tổng toàn bộ bằng 0. Đây là trạng thái sửa được một phần, **chưa được phát hành như kết quả đầy đủ tại 18:00**.

**Bước 4: khôi phục L3.** Nạp K3/K4 đúng một lần về hiện trạng theo K. Ứng viên có K1–K4, A0/B120, dương240/âm−120/ròng120. Kiểm từng khóa trước khi nâng mốc hoàn tất.

**Bước 5: thử lại L2/L3.** Bản ảnh của K2/K3/K4 được giao lại. Bảng hiện trạng vẫn có bốn khóa, cùng tiền từng khóa. Log nhận có thể tăng vì thêm attempt; số dòng active không tăng.

**Bước 6: thử lại cả L1–L3.** K1 cũng được giao lại. Kết quả hiện trạng vẫn bốn dòng, không biến thành năm hoặc tám dòng. Đây là phép thử cần thiết khi phạm vi phục hồi phải đọc chồng cả phần đã có.

| Trạng thái ứng viên | Tập khóa active | Count | A | B | Tổng ròng | Được chứng nhận đủ tới 18:00? |
|---|---|---:|---:|---:|---:|---|
| Trước sửa | K1 | 1 | 120 | Chưa có dòng | 120 | Không |
| Sau sửa và khôi phục L2 | K1,K2 | 2 | 0 | Chưa có dòng | 0 | Không |
| Sau L3 | K1,K2,K3,K4 | 4 | 0 | 120 | 120 | Có thể xét sau các cổng khác |
| Replay L2/L3 đúng | K1,K2,K3,K4 | 4 | 0 | 120 | 120 | Không thay đổi phạm vi đã chứng minh |
| Replay cả L1–L3 đúng | K1,K2,K3,K4 | 4 | 0 | 120 | 120 | Không thay đổi phạm vi đã chứng minh |

“Chưa có dòng” của B trước sửa không đồng nghĩa “B có doanh thu bằng 0 đã đầy đủ”. Giao diện có thể có quy tắc hiển thị tập rỗng riêng, nhưng hồ sơ nghiệm thu không được đánh tráo hai trạng thái.

### 4.4. Các kiểu sai mà tổng dễ đánh lừa

Mỗi hàng sau là **một ca độc lập**, bắt đầu từ baseline được mô tả. Không cộng kết quả các ca lại.

| Ca | Đầu vào và cách làm sai | Kết quả | Vì sao không đạt? |
|---|---|---|---|
| E1 | Chỉ có K1 nhưng so duy nhất net với oracle | 1 dòng, net120 | Thiếu ba khóa; A/B sai bù nhau |
| E2 | Từ chỉ K1, append toàn bộ bốn dòng chuẩn | 5 dòng, 4 khóa, net240; A120/B120 | K1 xuất hiện hai lần |
| E3 | Từ hiện trạng chuẩn, append lại bốn dòng | 8 dòng, 4 khóa, net240; A0/B240 | Cặp A vẫn bù nên tổng A không lộ lỗi trùng |
| E4 | Từ chuẩn, append riêng K1 và K2 | 6 dòng, 4 khóa, net120; A0/B120 | Cả tổng và tổng theo công ty đúng nhưng số dòng sai; dương360/âm−240 |
| E5 | Từ chuẩn, append lại riêng K2 | 5 dòng, 4 khóa, net0; A−120/B120 | Giao lại bản đảo bị tính thành đảo thêm lần nữa |
| E6 | Từ chuẩn, append lại riêng L3 | 6 dòng, 4 khóa, net240; A0/B240 | Lô thiếu trước đây trở thành lô bị cộng lặp |
| E7 | Sau khi có K2, loại K1 vì “đã đảo”, giữ K3/K4 | 3 dòng, net0; A−120/B120 | Thay định nghĩa phát sinh có dấu của contract |
| E8 | Chỉ giữ dòng dương của tập nguồn | 3 dòng, net240; A120/B120 | Làm mất bản đảo hợp lệ |

E4 đặc biệt quan trọng: mọi tổng ròng đều khớp. Chỉ so net và công ty là chưa đủ; cần count vật lý, khóa phân biệt, số lần mỗi K, tổng theo dấu và so field từng K. Một `SUM(DISTINCT Amount)` có thể tình cờ làm con số nhỏ lại, nhưng không chứng minh danh tính đúng và có thể loại hai dòng hợp lệ cùng amount trong dữ liệu khác.

### 4.5. Bốn quyết định thiết kế và lý do

1. **Hiện trạng dùng K, log dùng định danh lần giao riêng.** Nhờ đó có thể giữ lịch sử replay mà báo cáo không cộng thêm tiền. Nếu đưa RunId vào khóa hiện trạng, mục tiêu này bị phá vỡ.
2. **Giữ bản đảo như một dòng chứng từ riêng.** Quan hệ với hóa đơn gốc phục vụ giải thích; không dùng nó để gộp hoặc xóa cả hai phía. Quyết định này giữ được A có hai dòng tổng 0 khác với A không có dữ liệu.
3. **Cổng đầy đủ theo từng lượt và tập khóa.** L2 có thể đã được sửa trong khi L3 vẫn thiếu. Tổng tạm thời 0 hoặc tổng ban đầu 120 không đủ mở cổng 18:00.
4. **Phiên công bố tách khỏi ứng viên đang nạp.** Người đọc không thấy trạng thái L3 mới ghi một dòng. Việc chuyển phiên phải gắn manifest và bằng chứng quyền, không chỉ gắn giờ tải mới.

### 4.6. Sản phẩm bàn giao đầu-cuối

Phiếu học tập `RELOAD-DT06-R1` gồm hợp đồng ở mục 3.2, bốn khóa ở mục 4.1, nhật ký trước/sau sửa, bảng hiện trạng, bảng đối chiếu công ty/dấu và phép thử replay/quyền. Các quan sát dưới đây là **mô phỏng từ fixture**, không phải tuyên bố đã chạy trên SAP.

| Cổng | Given: điều kiện | When: thao tác | Then: kết quả bắt buộc và quyết định mẫu |
|---|---|---|---|
| G1 | Nguồn tại 18:00 có K1–K4; đích chỉ K1 | So net, count và công ty | Net cùng120 nhưng thiếu3; A+120/B−120. FAIL dữ liệu, không chứng nhận đầy đủ |
| G2 | Quy tắc lọc âm đã sửa; L2 có K2−120 | Phục hồi L2 theo đường đã duyệt | Đích K1/K2, net0, A0; L3 vẫn chưa đủ. PASS phần sửa L2, HOLD công bố18:00 |
| G3 | L3 yêu cầu K3+75/K4+45 | Áp vào ứng viên theo K | Đủ4 khóa, A0/B120, dương240/âm−120. PASS số liệu ứng viên |
| G4 | Ứng viên chuẩn bốn dòng | Giao lại L2/L3 và sau đó L1–L3 | Cả hai lần đều4 dòng/4 khóa, mọi field nghiệp vụ không đổi. PASS replay của phạm vi đã thử |
| G5 | Một ca độc lập của E4 | Đọc bảng hiện trạng có K1/K2 bị append thêm | 6 dòng/4 khóa, dương360/âm−240 dù net đúng. FAIL chống nhân bản; sửa lớp áp dụng, thử lại từ baseline có thẩm quyền |
| G6 | Cùng scope/version nhưng một K xuất hiện hai payload không giải thích được | Kiểm staging trước khi áp | Chặn ứng viên, giữ hai payload và bằng chứng. Không chọn ngẫu nhiên bản cuối |
| G7 | Mô hình quyền U-A/U-B/U-AB/U-0 đã chốt | Đọc, drill-down, filter và export | Đúng tập khóa/quyền mục7; không lấy tài khoản quản trị thay người dùng. PASS fixture quyền, runtime còn phải thử |
| G8 | Mọi cổng liên quan đạt và applied đã bền vững | Phê duyệt công bố lại | Manifest nối contract, phiên quy tắc, biên18:00,4 khóa và kết quả kiểm; không nâng checkpoint chỉ từ log received |

**Nhánh ngoại lệ:** nếu lần phục hồi L3 chỉ nhận K3 còn K4 chưa nhận, ứng viên có ba khóa/net75 sau khi L2 đã đúng. Cổng G3 FAIL độ đầy đủ; giữ phiên trước theo chính sách nhưng ghi rõ dữ liệu cũ/chưa đủ, không công bố 75 như số cuối cùng. Khi nhận K4 và kiểm chứng lại, tổng về120 với bốn khóa; không cộng bù một dòng tổng45 không có K4.

**Nhánh xung đột độc lập:** hai bản cùng K3 và cùng phiên có amount75/76. Fixture chuẩn không có cập nhật này. Không tự coi76 mới hơn do đến sau; chặn, giữ dấu vết và xác minh nguồn/phiên. Nếu nghiệp vụ thật sự có một thay đổi có thẩm quyền, phải lập oracle cho biên mới, không sửa oracle18:00 để hợp thức hóa lỗi replay.

### 4.7. Phiếu quan sát, sửa lỗi và phạm vi ký

Bảng sau điền cho hồ sơ `RELOAD-DT06-R1`. Đây vẫn là **quan sát giả lập**, không phải kết quả runtime SAP. Mỗi lượt lỗi có baseline riêng; chỉ các hàng ghi “nối” mới tiếp tục hàng trước. K1–K4 và số tiền nguồn không thay đổi.

| Lượt, đầu vào và thao tác | Quan sát giả lập cần lưu | Quyết định và retest nối được |
|---|---|---|
| R1, từ trạng thái chuẩn, gây E4 bằng append thêm K1/K2 | Sáu dòng vật lý/bốn khóa; A0/B120; dương360/âm−240/ròng120; K1 và K2 có hai bản active | FAIL hiện trạng dù mọi net khớp; giữ log attempt và mapping gây append, không chia tổng hoặc giấu bằng DISTINCT |
| R1-R, nối R1: sửa lớp áp bản ảnh, dựng lại ứng viên từ dữ kiện có thẩm quyền của cùng biên rồi giao lại L1–L3 | Bốn dòng/bốn khóa, K1=120/K2=−120/K3=75/K4=45; dương240/âm−120; A0/B120; lặp lần nữa không đổi field hoặc count | PASS retest chống nhân bản trong phạm vi này; bản nhận thô có thể còn nhiều attempt, nhưng report chỉ đọc hiện trạng đã kiểm |
| R2, ca riêng sau L2 đã đúng, L3 mới áp K3 | Ba khóa K1/K2/K3; A0/B75, net75; thiếu K4=45, applied chưa chứng minh hoàn tất L3 | HOLD công bố tới 18:00, dù received có thể ghi đã nhận request; không thay K4 bằng một dòng tổng |
| R2-R, nối R2: phục hồi phần còn lại theo tuyến hỗ trợ và giao lại cả L3 | K3 không bị cộng thêm; K4 xuất hiện đúng một lần; bốn khóa, A0/B120; manifest liên kết được các lần giao, trạng thái bền vững và biên 18:00 | PASS đầy đủ và replay fixture; chỉ cập nhật mốc hoàn tất khi cổng dữ liệu và bằng chứng applied cùng đạt |
| R3, ca riêng cùng K3/cùng phiên nhận 75 và76 mà chưa có thứ tự nguồn | Giữ hai payload, không có bằng chứng 76 là trạng thái nguồn mới; ứng viên không được chuyển thành phiên chính thức | CONFLICT, chưa có retest PASS; cần người phụ trách nguồn xác minh hoặc lập lại baseline có thẩm quyền, không tự lấy bản đến sau |
| R4, dùng ứng viên chuẩn với bốn danh tính thử | U-A: K1/K2, hai dòng/net0; U-B: K3/K4, hai dòng/net120; U-AB: bốn dòng/net120; U-0 bị từ chối cả chi tiết và tổng | PASS oracle quyền của fixture; report/drill-down/filter/export trên kết nối và danh tính thực vẫn NOT_TESTED nếu chưa thực hiện |

**Kết luận có phạm vi:** sau R1-R và R2-R, thiết kế học tập chứng minh nạp lại bản ảnh đúng K cho cùng fixture, contract và biên 18:00; R3 vẫn là một ca độc lập bị chặn đúng, không phải sự kiện đã được nhập vào tập chuẩn. Người phụ trách nghiệp vụ xác nhận oracle A/B và dấu; nhóm phát triển xác nhận mapping/semantics, nhóm phân tích giữ đối chiếu và quyền, nhóm vận hành nối nhật ký–applied–manifest. Hỗ trợ sản phẩm của tuyến thật, điều phối writer, độ mới sau phục hồi, continuity ở lịch kế tiếp và quyền runtime chỉ được ký khi có bằng chứng tương ứng. Không nâng một phép thử replay thành cam kết exactly-once cho mọi tình huống.

## 5. Logic áp dụng và truy vấn kiểm chứng

### 5.1. Thuật toán logic cho bản ảnh của fixture

Mã giả này không phải API của replication flow. Nó mô tả yêu cầu để người phát triển chọn cơ chế của nền tảng, không yêu cầu chèn SQL vào một bảng do dịch vụ quản lý.

```text
receive(delivery):
    ghi nhận danh tính delivery, contract và dấu vết đầu vào
    xác minh schema, quyền xử lý, scope và biên dữ liệu
    nếu thiếu trường khóa hoặc không giải nghĩa được loại bản ghi:
        đánh dấu BLOCKED; không công bố ứng viên

    với từng K trong lô:
        nếu có nhiều payload cho cùng K/cùng phiên mà chưa có quy tắc hợp lệ:
            đánh dấu CONFLICT; giữ bằng chứng; dừng cổng công bố
        nếu nguồn là bản ảnh đã được xác minh:
            nếu K chưa có: đưa bản ảnh vào trạng thái ứng viên
            nếu K đã có cùng payload: không tạo dòng active mới
            nếu K đã có payload khác:
                chỉ thay khi có thứ tự/phiên nguồn có thẩm quyền
                nếu không đủ bằng chứng: chặn, không lấy giờ nhận làm thứ tự
        nếu loại nguồn không phải bản ảnh:
            chuyển sang thuật toán đúng semantics, không dùng nhánh này

    đối chiếu trạng thái ứng viên với oracle cùng phạm vi/biên
    xác minh tính đầy đủ, replay và quyền theo kế hoạch
    commit ứng viên và điểm đã áp dụng theo cơ chế nền tảng hỗ trợ
    chỉ công bố khi manifest và cổng nghiệp vụ cùng hợp lệ
```

Một ràng buộc unique trên K giúp ngăn hai dòng active cùng danh tính, nhưng không chứng minh được chọn đúng payload hoặc không mất dòng. Nó cũng không thay thế cơ chế chống đua khi hai writer cùng xử lý, bảo toàn checkpoint hay xử lý lô chưa hoàn tất.

Thiết kế không nên có hai writer không được điều phối cùng sửa một phạm vi hiện trạng. Nếu có nhu cầu song song, phải xác định phân vùng sở hữu, thứ tự nguồn và hành vi lỗi. Đừng biến lỗi duplicate key thành lệnh “bỏ qua mọi lỗi insert”, vì như vậy có thể bỏ cả xung đột thật.

### 5.2. Kiểm một K có nhiều dòng active

Các truy vấn sau là SQL kiểm chứng trên schema học tập, không phải tên bảng SAP chuẩn và chưa được thực thi trên tenant. `CurrentCandidate` là quan hệ một phiên ứng viên đã được giới hạn về sổ0L, kỳ06/2026, VND. Cột amount lưu theo triệu đồng với kiểu thập phân; khi triển khai cần giữ đơn vị và scale thực tế.

```sql
SELECT SourceSystem, CompanyCode, FiscalYear,
       AccountingDocument, LineItem,
       COUNT(*) AS PhysicalRows
FROM CurrentCandidate
GROUP BY SourceSystem, CompanyCode, FiscalYear,
         AccountingDocument, LineItem
HAVING COUNT(*) > 1;
```

Kết quả chuẩn là rỗng. E4 trả hai nhóm K1/K2, mỗi nhóm có2 dòng. Không dùng `SELECT DISTINCT` ở report để giấu việc hiện trạng đã hỏng; sửa nguyên nhân ở đường nạp và nạp lại có kiểm soát.

Kiểm field khóa null phải làm trước khi group hoặc merge. `GROUP BY` vẫn có thể gom các dòng thiếu khóa, khiến chúng trông giống một đối tượng. Không tự điền một khóa rỗng mặc định chung cho nhiều chứng từ.

### 5.3. Kiểm tổng, dấu và tính đầy đủ theo công ty

```sql
SELECT CompanyCode,
       COUNT(*) AS PhysicalRows,
       SUM(CASE WHEN SignedAmountMillionVND > 0
                THEN SignedAmountMillionVND ELSE 0 END) AS PositiveAmount,
       SUM(CASE WHEN SignedAmountMillionVND < 0
                THEN SignedAmountMillionVND ELSE 0 END) AS NegativeAmount,
       SUM(SignedAmountMillionVND) AS NetAmount
FROM CurrentCandidate
GROUP BY CompanyCode;
```

Đúng sau phục hồi: A có2 dòng, dương120/âm−120/net0; B có2 dòng, dương120/âm0/net120. E4 làm A có4 dòng, dương240/âm−240/net0 nên truy vấn này phát hiện lỗi dù net A giữ0.

Cần thêm phép so tập khóa hai chiều và so field mỗi khóa. Nếu count và số theo dấu đều đúng, amount vẫn có thể bị phân bổ nhầm giữa hai khóa. Oracle có cùng quyền và biên, không phải export tình cờ của một phiên hiện tại khác.

```text
MissingKeys    = OracleKeys - CandidateKeys
UnexpectedKeys = CandidateKeys - OracleKeys
FieldMismatch  = các K có amount/currency/date/reference khác oracle
UniqueKeyCheck = mọi K chỉ có một dòng active
```

Đối với ca chuẩn, bốn kiểm tra đều sạch. So `COUNT(DISTINCT Amount)` không phải đếm khóa. Đếm khóa ghép nên dùng quan hệ group theo các cột khóa, không ghép chuỗi có nguy cơ va chạm.

### 5.4. MERGE không phải bùa chống trùng

SAP HANA có `MERGE INTO` để lựa chọn cập nhật/chèn theo điều kiện nối. Câu lệnh chỉ thực hiện điều kiện được viết; nó không tự biết “chứng từ này đã đảo”, “payload mới hơn” hay “lô L3 còn một dòng chưa nhận”. Nguồn merge phải đã được kiểm tính duy nhất và giải nghĩa trạng thái.

Với bản ảnh, tư duy đúng là đặt amount hiện trạng bằng amount của bản ảnh hợp lệ. Tư duy sai là đặt amount hiện trạng bằng amount cũ cộng amount bản ảnh mỗi lần nhận. Cả hai có thể được viết bằng SQL hợp lệ, nhưng chỉ một cách khớp semantics của fixture.

Nếu có bản ghi xóa kỹ thuật hoặc ảnh cũ đến sau xóa, cần thiết kế riêng theo version/generation và nguồn có thẩm quyền. Không coi việc không nhìn thấy K trong một lô delta là bằng chứng được xóa K. Lô delta không phải full snapshot hoàn chỉnh.

### 5.5. Checkpoint và dữ liệu phải kể cùng một câu chuyện

Giả sử log received ghi “L3 đã nhận”, nhưng dữ liệu bền vững mới có K3. Không được đánh mốc hoàn tất18:00. Ngược lại, đích đã có cả K3/K4 nhưng xác nhận hoàn tất bị mất, lần giao lại phải được áp an toàn và sau đó kiểm chứng lại, không nối thêm120.

Một thiết kế cần trả lời được bốn trạng thái lỗi:

| Điểm dừng | Có thể tin điều gì? | Cách tiếp tục cần chứng minh |
|---|---|---|
| Trước nhận lô | Chưa có bằng chứng nhận | Đọc lại đúng đoạn còn thiếu bằng tuyến hỗ trợ |
| Sau nhận, trước áp | Có đầu vào/log, chưa có hiện trạng bền vững | Áp lại từ staging hợp lệ; không nâng applied từ received |
| Sau áp, trước xác nhận | Dữ liệu có thể đã thay đổi | Đọc lại trạng thái/checkpoint, replay không đổi kết quả |
| Sau công bố, trước phản hồi giao diện | Phiên có thể đã được phát hành | Tra manifest/phiên hiện tại trước khi tạo phiên mới |

Đây là các ca thiết kế, không phải lời hứa một transaction SQL sẽ bao trùm được nguồn SAP, message broker, Datasphere và SAC. Với mỗi nền tảng, ghi rõ cơ chế commit, phục hồi và công bố đã thử, cùng giới hạn còn lại.

## 6. Ánh xạ vào SAP mà không thay đổi semantics của công cụ

### 6.1. Chốt source–interface–consumer–mode

Trước khi thiết kế replay, ghi đúng edition/release, object nguồn, kết nối và target. Replication flow có thể hỗ trợ các load type khác nhau tùy tổ hợp. Không giả sử Delta Only sẽ khôi phục lịch sử bị thiếu hoặc ghép tùy ý một Initial Only cũ với một Delta Only mới là liên tục.

Nếu cần đọc chồng L1 vì không biết L3 đã commit tới đâu, khả năng tiếp tục và tái thu nhận phải được xác minh theo cơ chế hỗ trợ. Không tự tạo một truy vấn trực tiếp tới giao diện không được phép chỉ để “lấy cho nhanh”. Không xóa queue/subscription/checkpoint ngoài thủ tục đã được phê duyệt.

### 6.2. Đừng sửa khóa của bảng dịch vụ theo trực giác

Khóa nghiệp vụ cần thiết của báo cáo và khóa metadata mà extractor cung cấp phải được đối chiếu. SAP có tài liệu về tình huống ODP DataSource mà replication flow suy khóa đích từ metadata nguồn và không cho định nghĩa lại khóa ngay trong flow ở tình huống ấy.

Vì vậy, nếu khóa kỹ thuật đang thiếu công ty hoặc một thành phần hạt quan trọng, không viết hướng dẫn “thêm tùy ý cột khóa trong replication flow rồi chạy tiếp”. Ghi blocker của tuyến, yêu cầu người phụ trách nguồn/sản phẩm đánh giá phương án được hỗ trợ và tác động tái khởi tạo. Bảng hiện trạng phục vụ báo cáo ở lớp sau vẫn cần khóa đúng và bằng chứng mapping; nó không thể khôi phục những dòng đã bị đè mất ở tầng trước chỉ bằng `DISTINCT`.

### 6.3. Resume và Restart Object có hậu quả khác nhau

Tài liệu SAP phân biệt tạm dừng/tiếp tục với khởi động lại đối tượng từ đầu. Trong Run Settings, `On Delta Interval` là cách chạy dài theo khoảng; `At Scheduled Time` xử lý phần delta sẵn có rồi hoàn tất, có thể chạy thủ công, theo lịch hoặc trong task chain. Tài liệu được dẫn không hỗ trợ `Restart Object` khi `Delta Load Run = At Scheduled Time`; không bỏ qua giới hạn này hoặc tự đổi chế độ để coi mọi lần chạy là tương đương. Người vận hành phải xác nhận đối tượng, chế độ, trạng thái và phạm vi tác động trước khi chọn hành động.

Đừng dạy “restart là chạy lại riêng những dòng lỗi” hoặc “resume luôn an toàn bất kể thời gian giữ lịch sử”. Nhu cầu của DT-06 là phục hồi đủ dữ liệu và giữ tính lặp an toàn; cách đáp ứng có thể là tiếp tục chuỗi đang được bảo toàn hoặc dựng lại một baseline đã được kiểm chứng, tùy điều kiện thực. Phải giữ bằng chứng để không làm mất nguồn phục hồi còn lại.

### 6.4. Hiện trạng, delta buffer và tầng tiêu thụ

Với một target có lớp active và delta, cần đọc đúng đối tượng tiêu thụ theo tài liệu. Những tùy chọn liên quan merge vào bảng active không tự đồng nghĩa với logic nạp lại theo khóa nghiệp vụ của ứng dụng. Không tự cộng active và delta bằng một `UNION ALL` tùy tiện rồi khẳng định đó là hiện trạng.

Trong BW/4HANA, kiểm khóa đối tượng, transformation, loại cập nhật, record mode và trạng thái request/activation. Trong Datasphere, kiểm target/run settings và đường view/model thực sự được SAC tiêu thụ. Trong SAC import, cần kiểm thêm dữ liệu/model phiên nào đã được nhập; upstream đúng không chứng minh story đã dùng phiên mới. Bài không cam kết một cấu hình duy nhất áp dụng cho mọi kiểu đích.

### 6.5. Các bằng chứng tối thiểu khi triển khai thật

- Định danh nguồn, CDS/DataSource được phép dùng và semantics bản ghi đã xác minh.
- Khóa, schema, mapping version và điều kiện lọc không loại số âm ngoài contract.
- Run/request/object và điểm nguồn có thể đối chiếu; không chỉ ảnh job màu xanh.
- Count theo từng bước, tập khóa thiếu/thừa, số theo dấu và công ty.
- Kết quả đọc sau commit qua đúng view/model/report/export dự kiến.
- Kết quả phục hồi sau lỗi ở những điểm đã lựa chọn; không suy ra mọi tình huống từ một replay thành công.

## 7. Quyền là một phần của kết quả nạp lại

Bản sao dữ liệu ở đích không tự kế thừa mọi giới hạn mà người dùng nhìn thấy tại nguồn. Tài khoản nạp có thể được duyệt đọc A và B, còn người xem chỉ được đọc một công ty. Mô hình quyền đích phải được thiết kế và thử trên đường tiêu thụ thực.

| Danh tính thử | Tập khóa sau phục hồi | Count | Tổng được xem | Điều không được kết luận |
|---|---|---:|---:|---|
| U-A | K1,K2 | 2 | 0 | “Không có dữ liệu” chỉ vì tổng0 |
| U-B | K3,K4 | 2 | 120 | Có quyền xem A chỉ vì tổng cũng120 |
| U-AB | K1,K2,K3,K4 | 4 | 120 | Mọi tài khoản khác cũng phải thấy120 |
| U-0 | Không được xem | Không trả chi tiết | Không được xem tổng | Có thể công khai tổng120 vì không lộ khóa |

Trước sửa, U-B không có dòng; sau sửa U-A có hai dòng bù trừ. Đây là hai trạng thái khác nhau, dù một giao diện có thể hiển thị0 cho tập rỗng theo chính sách. Cần thử tổng, drill-down, filter, export và kết nối đúng danh tính; không chỉ xem bằng tài khoản quản trị.

Kiểm tra replay cũng phải có quyền: reprocess bằng tài khoản vận hành không được vô tình phát hành view rộng quyền hơn, tạo export raw ở nơi U-0 đọc được hoặc dùng cache cũ gắn sai danh tính. Bằng chứng chi tiết chứng từ chỉ chia sẻ cho người xử lý được phép. Nhật ký không chứa mật khẩu, token hay toàn bộ dữ liệu ngoài phạm vi nhiệm vụ.

Nếu cần thử denied access, dùng tài khoản và bộ dữ liệu kiểm thử đã được duyệt. Lỗi mạng, service dừng hoặc request sai cú pháp không phải bằng chứng quyền đã chặn đúng. Ghi BLOCKED khi không thể quan sát hành vi authorization; sửa điều kiện kỹ thuật rồi thử lại theo kế hoạch.

## 8. Ma trận nghiệm thu nạp lại

Các ca dưới đây độc lập. “Chuẩn” nghĩa là cùng biên18:00, bốn khóa DT-06, bản ảnh và contract đã chốt. Không yêu cầu thực hiện thao tác tạo/đảo chứng từ trong SAP production.

| Ca | Baseline và thao tác | Kết quả cần đạt hoặc lỗi cần phát hiện |
|---|---|---|
| T01 | Đích chỉ K1; so cùng oracle | Thiếu3 khóa; A+120/B−120; FAIL dù net120 |
| T02 | Phục hồi L2 đúng filter | K1/K2, net0; chưa đủ18:00 |
| T03 | Từ T02 phục hồi L3 đầy đủ | 4 dòng/4 khóa, A0/B120, net120 |
| T04 | Từ chuẩn giao lại L2/L3 | Không đổi4 khóa và amount từng khóa |
| T05 | Từ chuẩn giao lại toàn bộ L1–L3 | Không tăng count/net; log attempt có thể tăng |
| T06 | Từ chuẩn append lại K1/K2 | Bắt6 dòng/4 khóa, dương360/âm−240 dù net đúng |
| T07 | Hai writer nhận cùng L3 trong thử được kiểm soát | Không công bố hai bản active của K3/K4; lưu kết quả điều phối/lỗi |
| T08 | Thiếu CompanyCode hoặc thành phần K ở staging | Chặn ứng viên; không lấp khóa mặc định |
| T09 | Hai payload cùng K/cùng phiên75 và76, chưa có thứ tự | CONFLICT; không tự chọn76 |
| T10 | Replay cũ đến sau phiên nguồn mới hợp lệ trong ca mở rộng riêng | Không làm lùi hiện trạng; nếu chưa xác minh thứ tự thì chặn |
| T11 | L3 mới nhận K3, K4 chưa nhận | Không ký đủ18:00; giữ bằng chứng thiếu K4 |
| T12 | Đích đã có K3/K4 nhưng mất xác nhận | Replay vẫn4 dòng/4 khóa; checkpoint đối chiếu được |
| T13 | Dùng tham chiếu INV-A làm khóa | Phát hiện mất/gộp K1/K2; không coi reversal là replay |
| T14 | Nối bảng tham chiếu đảo làm một dòng fact ra nhiều dòng | Count theo K và tổng thay đổi phải FAIL; sửa cardinality |
| T15 | U-A/U-B/U-AB/U-0 qua report/export | Tập khóa và số đúng bảng quyền |
| T16 | Đọc lại phiên đã công bố sau một lượt ứng viên lỗi | Phiên cũ giữ dữ kiện cũ và nhãn đúng; không trộn ứng viên chưa đạt |
| T17 | Thử thay schema/khóa hoặc contract giữa replay | Không coi là replay tương đương; đánh giá migration và retest |
| T18 | Lịch kế tiếp chạy sau phục hồi | Không nạp lặp phạm vi cũ thành tiền mới; manifest liên tục, kiểm đủ biên mới |

T10 là kiểm thử mở rộng về version, không thay đổi dữ kiện DT-06 hay oracle18:00. Nếu bài toán thực chưa có cơ chế source version đủ tin cậy, kết quả mong đợi là chặn/đối chiếu lại, không tự bịa một cột tăng dần rồi coi nguồn đã hỗ trợ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong bài | Cách sửa và bằng chứng cần thử lại |
|---|---|---|
| Append mọi lần chạy | E2/E3 làm net240 | Tách log và hiện trạng; replay theo semantics/K; kiểm count và khóa |
| Đưa RunId vào khóa active | Mỗi lần thử tạo bản mới | RunId thuộc lineage; K quyết định hiện trạng |
| Dùng amount để nhận diện trùng | Có thể gộp giao dịch hợp lệ cùng tiền | Dùng khóa đủ hạt; so amount sau khi match K |
| Giữ net120 là đủ | Không thấy L2/L3 thiếu hoặc E4 | So công ty, count vật lý, khóa và dấu |
| Chỉ dùng DISTINCT trong report | Che lỗi tầng nạp và có thể mất dữ liệu | Sửa tầng tạo trùng, phục hồi từ nguồn có thẩm quyền |
| Lọc âm để bỏ “bản lặp” | Mất K2, A sai120 | Giải nghĩa thao tác riêng; giữ dòng đảo âm hợp lệ |
| Bỏ gốc vì đã có đảo | A còn−120 theo contract này | Giữ cả hai khóa; quan hệ đảo chỉ bổ sung truy vết |
| Ghi completed sau L2 | Tổng0 nhưng B vẫn thiếu | Cổng đủ từng lượt tới biên18:00 |
| Dùng received làm applied | Có log nhưng đích thiếu K4 | So dữ liệu bền vững và checkpoint đã kiểm |
| Chọn payload đến sau thắng | Ảnh cũ có thể đè ảnh mới | Dựa nguồn có thẩm quyền; chặn nếu chưa đủ thứ tự |
| Thấy K vắng trong delta rồi xóa | Xóa dòng không thay đổi | Chỉ xóa theo semantics nguồn hoặc snapshot hoàn chỉnh đã xác nhận |
| Restart để “lấy riêng lỗi” | Có thể khởi động từ đầu và đổi biên | Phân biệt resume/restart; kiểm phạm vi và quy trình hỗ trợ |
| Kiểm quyền bằng admin | Không chứng minh U-A/U-B/U-0 | Chạy đường report/export đúng từng danh tính |
| Chia tổng cho số lần nhận | Tình cờ sửa ca đều trùng, phá ca trùng không đều | Sửa theo K và payload, không sửa số tổng |

## Bài thực hành

Mỗi bài độc lập, trừ khi nói rõ tiếp nối. Dùng bốn dòng, đơn vị triệu VND và biên18:00 của mục4; không thay đổi nguồn để ép kết quả.

### Bài 1 — Khóa nào quyết định hiện trạng?

Một nhóm chọn `(SourceSystem, FiscalYear, AccountingDocument, LineItem, RunId)` làm khóa bảng báo cáo; nhóm khác dùng `(SourceSystem, CompanyCode, FiscalYear, AccountingDocument, LineItem)`. Hãy giải thích hai lỗi khác nhau của phương án đầu, và đặt RunId ở đâu. Vì sao không thay AccountingDocument bằng tham chiếu INV-A cho hai dòng A?

### Bài 2 — Khôi phục chưa đủ nhưng tổng từng lúc trông hợp lý

Trước sửa chỉ K1. Sau sửa filter, L2 thành công nhưng L3 vẫn chưa chạy. Tính count, A, B và net ở hai thời điểm. Sau khi L3 tới đủ, tính tổng dương/âm/ròng. Viết một điều kiện Given–When–Then chặn phát hành khi chỉ L2 đã xong.

### Bài 3 — Tổng đúng nhưng dòng trùng

Bắt đầu từ hiện trạng chuẩn, tác vụ append lại riêng K1 và K2. Tính số dòng vật lý, số khóa phân biệt, net theo công ty, tổng dương và tổng âm. Những kiểm tra nào bắt lỗi mà net không bắt được? Không dùng DISTINCT để sửa.

### Bài 4 — Replay một bản ảnh không phải cộng thêm tiền

Sau khi có đủ K1–K4, L3 được giao lại ba lần với đúng hai bản ảnh75 và45, cùng contract. Nêu kết quả đúng của hiện trạng. Nếu mỗi lần đều append, tính count vật lý, A, B, net, dương và âm sau ba lần giao lại. Giải thích vì sao log nhận có nhiều dòng chưa đủ để kết luận hiện trạng sai.

### Bài 5 — Xung đột và commit không chắc kết quả

Ca5a: cùng một lượt/phiên có hai bản K3 với amount75 và76, chưa có bằng chứng thay đổi nguồn. Ca5b độc lập: L3 đã được đích commit đủ nhưng bộ điều phối không nhận xác nhận. Nêu hành vi cần có cho từng ca, bằng chứng cần giữ và điều không được làm với checkpoint.

### Bài 6 — Quyền và hồ sơ bàn giao

U-A thấy net0, U-B thấy net120; trước sửa U-B không có dòng. Hãy xác định tập khóa đúng của mỗi người sau sửa và giải thích vì sao chỉ so số hiển thị không đủ. Viết cổng nghiệm thu replay kết hợp export cho U-B và yêu cầu đối với U-0. Nêu bốn thành phần của hồ sơ RELOAD-DT06-R1.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sáu bài thực hành</summary>

**Bài1.** Phương án đầu thiếu CompanyCode và thêm RunId vào khóa active. Thiếu công ty có nguy cơ va chạm khi mở rộng phạm vi; thêm RunId cho phép cùng chứng từ có bản active mới mỗi lần chạy. RunId giữ trong log/lineage liên kết tới dữ liệu, không làm danh tính nghiệp vụ thay đổi. INV-A là quan hệ giữa gốc/đảo chứ không phải K; K1/K2 phải cùng tồn tại để A có hai dòng tổng0.

**Bài2.** Trước sửa:1 dòng, A120, B không có dòng, net120. Sau L2:2 dòng, A0, B chưa có dòng, net0; chưa đầy đủ. Sau L3:4 dòng/4 khóa, A0/B120, dương240/âm−120/ròng120. GWT: Given contract18:00 cần K1–K4 và L3 chưa hoàn tất; When L2 vừa được phục hồi và net thành0; Then chưa chứng nhận/công bố đủ18:00, giữ bằng chứng thiếu K3/K4 và tiếp tục khôi phục L3 theo tuyến được duyệt.

**Bài3.** Có6 dòng vật lý/4 khóa, A0/B120, net120, dương360 và âm−240. Count theo K cho K1/K2 là2, tổng theo dấu lệch chuẩn240/−120, so tập bản ghi và field theo K bắt được lỗi. Net và net theo công ty đều không đổi nên không đủ. Sửa cách áp dụng replay rồi dựng lại ứng viên đúng theo quy trình, không che bằng report DISTINCT.

**Bài4.** Đúng vẫn4 dòng/4 khóa, A0/B120, net120, dương240/âm−120. Append ba lần L3 thêm6 dòng và360: tổng10 dòng vật lý/4 khóa, A0/B480, net480, dương600/âm−120. Log ghi mọi attempt có thể hợp lệ; hiện trạng/báo cáo mới là nơi phải không cộng lặp. Cần biết lớp và semantics của đối tượng đang đếm.

**Bài5.** 5a là xung đột chưa giải nghĩa: giữ cả payload, contract, định danh giao và bằng chứng biên; chặn ứng viên/công bố, xác minh nguồn có thẩm quyền. Không chọn76 vì đến sau và không đổi oracle. 5b cần tra trạng thái bền vững/manifest theo cơ chế nền tảng rồi replay an toàn; hiện trạng vẫn4 khóa/120. Không lấy “không nhận xác nhận” làm bằng chứng chưa ghi, cũng không nâng checkpoint từ received khi chưa chứng minh applied đầy đủ.

**Bài6.** U-A chỉ K1/K2, hai dòng/net0; U-B chỉ K3/K4, hai dòng/net120. Tập rỗng trước sửa của B khác hai dòng bù trừ của A; số0 hoặc120 không mô tả quyền hay độ đầy đủ. GWT: Given trạng thái chuẩn và U-B chỉ quyền B; When replay L3 theo cơ chế đã thử rồi U-B mở/export report; Then vẫn đúng K3/K4 một lần mỗi khóa, amount75/45, count2/net120, không có khóa A hoặc tổng ngoài quyền. U-0 không được đọc chi tiết lẫn tổng, kể cả export; lỗi kỹ thuật không thay ca deny. Hồ sơ có contract/schema/key mapping, nhật ký L1–L3 và các attempt, oracle/đối chiếu khóa–dấu–công ty, manifest/quyền/quan sát–retest và trách nhiệm xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Tính lặp an toàn có chứng minh dữ liệu đã đầy đủ không? Nêu phản ví dụ DT-06.
2. Vì sao bản đảo−120 không phải bản gửi lại của dòng+120?
3. Vì sao unique key chưa đủ chứng nhận đúng hiện trạng?
4. Trong ca E4, những tổng nào vẫn đúng và số kiểm soát nào lệch?
5. Khi nào log có nhiều bản cùng K là hợp lệ, và khi nào đó là lỗi?
6. Vì sao không dùng giờ nhận để giải quyết hai payload khác nhau cùng K?
7. Resume và Restart Object có thể được coi là hai tên của cùng một hành động không?
8. Dữ liệu upstream đúng có tự chứng minh SAC/export đúng phiên và đúng quyền không?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Không. Chỉ K1 được áp lặp theo khóa vẫn1 dòng/net120 nhưng thiếu K2/K3/K4 và sai A/B. Cần cổng đầy đủ riêng.
2. Hai chứng từ có khóa khác nhau, cùng tồn tại hợp lệ; dấu âm đã là dữ kiện nghiệp vụ. Tham chiếu đảo nối quan hệ, không thay danh tính.
3. Có thể không trùng nhưng thiếu dòng, sai amount, sai payload mới/cũ, sai phạm vi hoặc checkpoint. Unique chủ yếu chặn nhiều bản active cùng K theo cấu hình.
4. Net120 và A0/B120 vẫn đúng; physical count6 thay4, K1/K2 có2 bản, dương360 thay240 và âm−240 thay−120.
5. Log nhận giữ nhiều attempt theo danh tính giao có thể hợp lệ. Bảng hiện trạng có nhiều dòng active cùng K trái contract là lỗi; các phiên snapshot cũng chỉ được cộng trong một phiên.
6. Truyền lại, trễ mạng hoặc chạy bù có thể làm ảnh cũ tới sau ảnh mới. Cần nguồn version/thứ tự có thẩm quyền hoặc một snapshot đã kiểm chứng; thiếu thì chặn, không đoán.
7. Không. Cần đọc đúng tài liệu, loại flow, chế độ lịch và trạng thái; Restart Object trong tài liệu SAP được dẫn là bắt đầu lại từ đầu, không có nghĩa chỉ đọc riêng phần lỗi.
8. Không. Phải kiểm đường live/import, model/phiên tiêu thụ, filter/quyền và export bằng đúng danh tính. Không lấy tài khoản admin hoặc ảnh upstream làm bằng chứng thay thế.

</details>

## Checklist nghiệm thu thiết kế nạp lại

- [ ] Hạt dữ liệu và đầy đủ các thành phần khóa nguồn đã được xác minh.
- [ ] Run/request/event/snapshot identity được tách khỏi K của hiện trạng.
- [ ] Bản ảnh, delta cộng dồn, delete và reversal nghiệp vụ không bị dùng lẫn.
- [ ] Giữ nguyên cặp amount–currency, dấu và đơn vị triệu VND của fixture.
- [ ] Không lọc bỏ số âm hoặc xóa riêng dòng gốc ngoài định nghĩa được duyệt.
- [ ] Cùng K/cùng phiên khác payload có quy tắc chặn hoặc xử lý có thẩm quyền.
- [ ] Không dùng giờ nhận tùy ý làm thứ tự nguồn.
- [ ] Staging và cổng công bố ngăn lộ một phần L3 như kết quả đầy đủ.
- [ ] Replay L2/L3 và replay L1–L3 không đổi bốn khóa, amount và tổng chuẩn.
- [ ] So cả count vật lý, khóa phân biệt, missing/extra, field từng K và tổng theo dấu/công ty.
- [ ] Log received, trạng thái applied và manifest công bố nối được tới cùng biên dữ liệu.
- [ ] Phục hồi sau mất xác nhận không cộng lặp và không nâng checkpoint thiếu chứng cứ.
- [ ] Giới hạn Resume/Restart và lịch sử phục hồi được ghi theo đúng tuyến hỗ trợ.
- [ ] Quyền U-A/U-B/U-AB/U-0 được thử qua tổng, chi tiết, filter và export.
- [ ] Giữ quan sát lỗi, phiên quy tắc trước/sau và retest liên kết rõ ràng.
- [ ] Kết quả fixture không được trình bày như bằng chứng đã chạy trên SAP production.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây xác minh khái niệm và giới hạn sản phẩm. Chọn đúng edition/release/connection/target khi áp dụng. Fixture DT-06, thuật toán, nhãn contract và bảng nghiệm thu là thiết kế học tập, không phải payload hay workflow mặc định của SAP.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận nguồn–đích và load type; không suy khả năng một tuyến chỉ từ tên delta.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): ý nghĩa Initial/Delta Only và lưu ý nhất quán khi bỏ nạp đầu.
3. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): pause/resume, lịch và Restart Object; kiểm tra hậu quả trước khi phục hồi.
4. [SAP KBA 3833833 — Handling DataSource key definitions exposed through ODP when using SAP Datasphere Replication Flow](https://userapps.support.sap.com/sap/support/knowledge/en/3833833): quan hệ giữa khóa ODP metadata và khóa đích trong tình huống được mô tả; không tự giả định có thể đổi khóa ngay trong flow.
5. [SAP HANA SQL Reference — MERGE INTO Statement, 2.0 SPS08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/3226201f95764a57810dd256c9524d56.html): cơ chế match/update/insert theo điều kiện SQL; không thay kiểm tra khóa và semantics.
6. [SAP Help — Aggregation Type, SAP NetWeaver 7.40](https://help.sap.com/docs/SAP_NETWEAVER_740/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/4a489c46826114d1e10000000a42189c.html): phân biệt after-image/overwrite với additive delta trong tài liệu phiên bản này; cần đối chiếu cấu hình BW/4HANA thực tế.
7. [SAP Learning — Configuring Reversal Reasons](https://learning.sap.com/courses/detailing-configuration-of-r2r-posting-processes/configuring-reversal-reasons_c1670f9a-744f-464b-ba15-c3cb5b0a6ac1): phân biệt reversal, lựa chọn negative posting và ngày đảo; dấu tiền DT-06 là dữ kiện đã chốt, không phải quy tắc dấu cho mọi bút toán SAP.
8. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html): bảo vệ phạm vi dữ liệu ở Datasphere; phải kiểm tra đúng loại space và đường tiêu thụ.
9. [SAP Help — Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html): cấu hình nguồn/đích và các thuộc tính liên quan target; không đồng nhất lựa chọn merge của dịch vụ với một thuật toán nghiệp vụ tự viết.
