# Đánh giá tác động của khóa thiếu đến số liệu báo cáo

> **Trọng tâm bài học:** Đánh giá khóa thiếu bằng quan hệ va chạm giữa các danh tính nguồn, tập dòng còn lại và tác động đến từng chiều báo cáo. **Nguyên tắc cốt lõi:** Chỉ kết luận khi grain, full K, multiplicity, payload và nhóm cùng khớp tại một scope/cut; tổng tiền khớp không chứng minh còn đủ item hoặc đúng phân bổ.

## Mục tiêu học tập

- Viết grain current item và chứng minh vai trò từng thành phần K bằng cặp va chạm cụ thể.
- Phân biệt mất trường khóa, mất giá trị qua mapping, sai grain và fan-out ở lớp báo cáo.
- Tính tác động của overwrite và SUM thiếu item lên số dòng, tiền từng currency và bốn ô channel.
- Kiểm chứng cập nhật, delete, zero và replay bằng full-row expected độc lập tại B1.
- Định vị biên đầu tiên làm mất danh tính thay vì sửa K aDSO theo biểu hiện của Query.
- Bàn giao hồ sơ tác động với quyết định lab, ngoại lệ và lớp bằng chứng SAP còn chưa xác minh.

## 1. Một tổng khớp chưa chứng minh rằng còn đủ chứng từ

Một báo cáo có thể khớp tổng VND và USD với nguồn nhưng không còn trả lời đúng doanh thu theo kênh, số dòng chứng từ hay tình trạng một khoản điều chỉnh. Khi hai dòng khác nhau bị coi là cùng một khóa, bước sau có thể ghi đè mất một dòng hoặc gộp tiền của chúng rồi giữ một thuộc tính không còn đại diện cho cả nhóm. Tổng hợp ở Query không thể khôi phục danh tính đã bị loại bỏ từ trước.

Bài này xét **tác động của khóa thiếu trong aDSO đến báo cáo**, thuộc module SAP Data Analytics. Đầu ra là một hồ sơ có grain, hợp đồng khóa, danh sách va chạm, số kiểm soát và quyết định về khả năng sử dụng kết quả. Không chỉ trả lời “khóa nào đúng”, người học cần chỉ ra sai ở dòng nào, nhóm nào, tại điểm cắt nào và bằng chứng nào đủ để kết luận.

Mọi mã hệ thống, chứng từ, sự kiện và dữ liệu trong bài đều là tổng hợp. JavaScript chỉ xử lý mảng, Map và object trong bộ nhớ; không có kết nối SAP, SQL, mạng, DTP, activation, sửa metadata hoặc triển khai. Mô hình “ghi đè cuối mảng” được định nghĩa riêng để phản chứng, không dự đoán dòng nào sẽ thắng trong một request SAP thật.

Trong tài liệu SAP về Standard DataStore Object, active data có semantic key do người mô hình hóa xác định; đặc tính ngoài khóa và cách cập nhật key figure cần được phân biệt. Do đó, đánh giá khóa phải đi cùng grain và quy tắc cập nhật, không suy từ riêng tên trường. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

## 2. “Thiếu khóa” gồm nhiều lỗi không được sửa giống nhau

| Dạng lỗi | Ví dụ | Tác động cần kiểm | Không nên làm |
|---|---|---|---|
| Thiếu thành phần trong định nghĩa K | Bỏ company khỏi K dòng chứng từ | Hai chứng từ khác công ty va chạm | Thêm amount vào khóa để có vẻ hết trùng |
| Có trường trong thiết kế nhưng mapping không truyền | item nguồn có, đích nhận rỗng | Nhiều item thành cùng danh tính | Điền cùng một mã mặc định rồi nghiệm thu |
| Chuyển đổi làm mất thông tin | Chuỗi "001" bị đổi thành 1 hoặc cắt mã | Không còn nối được nguồn theo hợp đồng | Coi mọi mã dạng số là số đo |
| Thiếu namespace | Bỏ source hoặc client | Mã giống nhau từ các phạm vi bị nhập | Lấy tên hệ thống hiển thị thay bằng chứng |
| Sai grain, không chỉ thiếu trường | Lưu current state nhưng dùng eventId làm K | Nhiều ảnh của cùng dòng cùng tồn tại | Cộng mọi ảnh hiện trạng |
| Giá trị khóa không hợp lệ | company null hoặc array có slot khuyết | Danh tính không thể xác nhận | Biến UNKNOWN thành một công ty giả |
| Mất khóa sau phép nối/chiếu | aDSO đúng, CompositeProvider làm fan-out | Báo cáo nhân dòng hoặc đổi nhóm | Kết luận aDSO sai chỉ vì Query sai |
| Mô hình tổng hợp có chủ ý | Một dòng công ty–kênh–tháng | Không còn grain item theo thiết kế | So row count tổng hợp bằng row count chứng từ |

Thiếu thành phần K là một quan hệ **nhiều danh tính nguồn → một danh tính đích**. Giá trị NULL, blank và thông tin không có trong extract là vấn đề khác: phải xác nhận liệu dòng đó có thể định danh, có đang thuộc scope và có đủ bằng chứng hay không. Một bộ kiểm tra không nên đổi tất cả về cùng một chuỗi rỗng vì cách đó biến lỗi dữ liệu thành va chạm có vẻ hợp lệ.

Không phải cứ thêm nhiều trường vào K là an toàn. Amount, trạng thái hoặc kênh có thể thay đổi mà dòng chứng từ vẫn là cùng đối tượng. Thêm chúng vào khóa current state làm cập nhật trở thành dòng mới, che lỗi thay vì giữ đúng grain.

### 2.1. Bốn danh tính cần tách

1. **K nghiệp vụ:** dòng nào đang được theo dõi.
2. **Phiên bản:** ảnh nào mới hơn của cùng K theo hợp đồng nguồn.
3. **E sự kiện:** thay đổi nào được giao; cùng E có thể được nhận lại.
4. **R lần nhận:** lần truyền, request hoặc run đang quan sát.

Một R mới không chứng minh phát sinh dòng chứng từ mới. Hai item cùng document có thể là hai dòng hợp lệ. Hai bản nhận cùng E và cùng payload có thể là replay. Muốn nhận diện chúng cần giữ đúng danh tính tương ứng, không chỉ so số tiền.

## 3. Chốt grain và phạm vi trước khi chọn trường

Grain của fixture là:

> Một trạng thái hiện tại của một item chứng từ, thuộc một source, client, company, fiscal year và ledger cụ thể.

Hợp đồng khóa bảy thành phần của bài:

```text
K = [source, client, company, year, document, item, ledger]
```

K giữ primitive string, kể cả year và item. Amount là số nguyên có dấu theo đơn vị nhỏ nhất quy định trong lab. Currency là data field có miền riêng; kênh là thuộc tính báo cáo có thể thay đổi. ID r01…r13 chỉ giúp đọc fixture, không là K thay thế trong mô hình.

| Thành phần | Câu hỏi phân biệt | Cặp phản chứng ở baseline |
|---|---|---|
| source | Mã thuộc hệ nguồn nào? | r01 / r04 |
| client | Cùng source nhưng client khác có cùng đối tượng không? | r01 / r05 |
| company | Chứng từ của pháp nhân/đơn vị nào? | r01 / r03 |
| year | Mã chứng từ có lặp qua năm không? | r01 / r06 |
| document | Hai chứng từ cùng item có còn độc lập không? | r01 / r08 |
| item | Hai dòng trong cùng chứng từ có khác nhau không? | r01 / r02; r10 / r11 |
| ledger | Cùng số chứng từ trong hai ledger có được gộp không? | r01 / r07 |

Đây là bằng chứng đủ cho fixture, **không** là danh sách trường bắt buộc cho mọi DataSource SAP. Một provider có grain khác có thể cần khóa khác. Muốn đưa kết luận vào thiết kế thật phải có định nghĩa provider, release, ledger/view, quy tắc document numbering, scope và mapping tương ứng.

Phạm vi đối chiếu cũng là một phần hợp đồng. Toàn bộ baseline gồm nhiều source, client, company, year và ledger có chủ ý để tạo phản chứng. Cohort C dùng ở phần lỗi thiếu item được lọc riêng:

```text
C = source A, client 100, company 1000, year 2026, ledger 0L
C có r01, r02, r08, r09, r10, r11.
Không suy rằng các dòng ngoài C là lỗi hoặc bị mất.
```

Mỗi bảng kết quả phải ghi FULL hay C, baseline hay sau e1–e4. So hai kết quả không cùng scope/cut dễ tạo “sai lệch do khóa” giả.

### 3.1. Luồng đánh giá từ bằng chứng đến quyết định

```mermaid
flowchart TD
  A["Chốt câu hỏi current item hoặc aggregate"] --> B["Đóng băng scope, cut và baseline độc lập"]
  B --> C["Kiểm miền, namespace và full K"]
  C --> D["Profile va chạm khi bỏ thành phần"]
  D --> E["Mô hình overwrite thiếu item"]
  D --> F["Mô hình SUM và channel cuối"]
  E --> G["So missing, extra, duplicate và payload"]
  F --> G
  G --> H["So nhóm currency và channel"]
  H --> I["Ghi ảnh hưởng và biên đầu tiên sai"]
  I --> J{"Đủ bằng chứng cho câu hỏi đã chốt?"}
  J -->|"Có, chỉ trong lab"| K["Kết luận PASS hoặc FAIL logic"]
  J -->|"Thiếu scope hoặc metadata"| L["HOLD và liệt kê bằng chứng thiếu"]
```

Hai nhánh E và F là hai phản chứng độc lập, không được cộng kết quả với nhau. Cổng J không chỉ hỏi tổng tiền: nếu thiếu một item bằng zero hoặc sai channel mà tổng currency khớp, kết luận vẫn FAIL đối với lời hứa current-item/báo cáo kênh. PASS logic cũng không bỏ qua yêu cầu quyền và runtime thực tế ở ngoài sơ đồ lab.

## 4. Hành vi aDSO phải được hiểu trong đúng cấu hình

Ở Standard aDSO, nhận ra cùng semantic key có liên hệ với xử lý thay đổi khi activation. Ví dụ chính thức của SAP cho thấy một giá trị mới thay giá trị cũ theo quy tắc overwrite và change log ghi nhận sự thay đổi. Bài này dùng mô hình thuần bộ nhớ để kiểm ý nghĩa danh tính, không mô phỏng các bảng hoặc thuật toán activation SAP. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

Ba đường lỗi cần đánh giá riêng:

| Cách xử lý mô hình | Khi K thiếu | Một điều có thể xảy ra trong mô hình | Bằng chứng cần |
|---|---|---|---|
| Overwrite ảnh hiện trạng | Hai item chung K rút gọn | Một ảnh thay ảnh còn lại | Tập full K và payload sau xử lý |
| SUM cho số đo nhưng thuộc tính chọn một giá trị | Hai kênh chung K rút gọn | Tổng tiền còn, phân bổ kênh sai | Nhóm theo chiều báo cáo và nguồn đóng góp |
| Append mọi lần nhận | K dùng request/event hoặc không hợp nhất hiện trạng | Replay và ảnh sửa bị cộng như phát sinh mới | Danh tính E, phiên bản, K và cut |

Nguồn after-image và nguồn additive không được dùng cùng phép toán chỉ vì cùng có amount. Tài liệu delta của SAP phân biệt MOVE/overwrite với SUM theo dạng ảnh; thứ tự các ảnh cùng khóa cũng có ý nghĩa. Vì vậy đổi từ overwrite sang SUM chỉ để “khớp tổng” là đổi hợp đồng dữ liệu, không sửa danh tính. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Không lấy hành vi của Standard để áp đồng loạt cho Data Mart hoặc Staging. Các vùng đọc và cách sử dụng bảng phụ thuộc modeling properties. Request/package/record là tọa độ kỹ thuật, không tự thay semantic key. Bài cũng không đọc trực tiếp bảng vật lý aDSO để làm giao diện tích hợp. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

## 5. Baseline độc lập để tìm va chạm

Quy ước tiền: VND dùng đồng; USD dùng cent. Không có tỷ giá, không cộng hai currency. Tất cả dòng ở bảng sau thuộc cùng snapshot tổng hợp B0. Các mã A/B và 100/200 chỉ là namespace trong lab, không trỏ tới hệ thống thật.

| id | source | client | company | year | document | item | ledger | currency | amountMinor | channel |
|---|---|---|---|---|---|---|---|---|---:|---|
| r01 | A | 100 | 1000 | 2026 | 9001 | 001 | 0L | VND | 100000 | ONLINE |
| r02 | A | 100 | 1000 | 2026 | 9001 | 002 | 0L | VND | 40000 | STORE |
| r03 | A | 100 | 2000 | 2026 | 9001 | 001 | 0L | VND | 60000 | ONLINE |
| r04 | B | 100 | 1000 | 2026 | 9001 | 001 | 0L | VND | 20000 | STORE |
| r05 | A | 200 | 1000 | 2026 | 9001 | 001 | 0L | VND | 30000 | ONLINE |
| r06 | A | 100 | 1000 | 2025 | 9001 | 001 | 0L | VND | -10000 | STORE |
| r07 | A | 100 | 1000 | 2026 | 9001 | 001 | 2L | VND | 15000 | ONLINE |
| r08 | A | 100 | 1000 | 2026 | 9002 | 001 | 0L | VND | 0 | ONLINE |
| r09 | A | 100 | 1000 | 2026 | 9003 | 001 | 0L | VND | -25000 | STORE |
| r10 | A | 100 | 1000 | 2026 | 9004 | 001 | 0L | USD | 10000 | ONLINE |
| r11 | A | 100 | 1000 | 2026 | 9004 | 002 | 0L | USD | -2000 | STORE |
| r12 | A | 100 | 2000 | 2026 | 9005 | 001 | 0L | VND | 5000 | STORE |

Mỗi dòng có version ban đầu bằng 1. Version không thuộc K. Hai dòng âm vẫn là dòng hiện hữu. r08 bằng zero vẫn là chứng từ trong scope, không được tự bỏ vì không đóng góp SUM.

### 5.1. Số kiểm soát B0

| Scope/currency | Số dòng | Tổng amountMinor |
|---|---:|---:|
| FULL / VND | 10 | 235000 |
| FULL / USD | 2 | 8000 |
| C / VND | 4 | 115000 |
| C / USD | 2 | 8000 |

Tính tay VND FULL: 100000 + 40000 + 60000 + 20000 + 30000 − 10000 + 15000 + 0 − 25000 + 5000 = 235000. USD: 10000 − 2000 = 8000 cent, tức 80,00 USD trong lab.

| C, theo kênh | Số dòng nguồn | Tổng amountMinor |
|---|---:|---:|
| VND / ONLINE | 2 | 100000 |
| VND / STORE | 2 | 15000 |
| USD / ONLINE | 1 | 10000 |
| USD / STORE | 1 | -2000 |

Số dòng là số item ở grain nguồn, không phải số ô Query. Bảng này có bốn ô nhưng sáu dòng đóng góp. Hai số lượng đó không cần bằng nhau.

### 5.2. Profile khóa rút gọn

| Bỏ đúng một thành phần khỏi K trên FULL | Số khóa phân biệt | Nhóm va chạm đáng chú ý |
|---|---:|---|
| Không bỏ | 12 | Không có |
| source | 11 | r01/r04 |
| client | 11 | r01/r05 |
| company | 11 | r01/r03 |
| year | 11 | r01/r06 |
| document | 7 | r01/r08/r09/r10; r02/r11; r03/r12 |
| item | 10 | r01/r02; r10/r11 |
| ledger | 11 | r01/r07 |

Bỏ document còn tạo một nhóm chứa cả VND và USD. Profile chỉ đếm danh tính; nó **không** cho phép cộng amount của nhóm đó. Khi đánh giá mô hình tổng hợp, currency phải được giữ theo hợp đồng số đo hoặc có quy tắc chuyển đổi đã xác minh. Không sửa một va chạm bằng cách tạo tổng chéo đơn vị.

Một profile không có va chạm trên sample nhỏ cũng chưa chứng minh K đúng cho mọi dữ liệu. Cần grain và quy tắc nguồn bao phủ các trường hợp chưa xuất hiện: năm mới, client khác, ledger khác, nhiều item, chứng từ đảo, mapping đổi mã.

## 6. Hai phản ví dụ: mất tiền và không mất tổng

Chỉ xét cohort C, theo đúng thứ tự r01, r02, r08, r09, r10, r11.

### 6.1. Thiếu item và ghi đè cuối mảng

Mô hình sai nhận khóa K trừ item. Mỗi lần gặp lại khóa rút gọn, toàn payload sau thay payload trước. Kết quả chỉ còn bốn dòng:

| document | Ảnh còn trong mô hình | currency | amountMinor | channel |
|---|---|---|---:|---|
| 9001 | r02 | VND | 40000 | STORE |
| 9002 | r08 | VND | 0 | ONLINE |
| 9003 | r09 | VND | -25000 | STORE |
| 9004 | r11 | USD | -2000 | STORE |

VND còn 15000, lệch −100000 so C. USD còn −2000, lệch −10000 cent. Đảo thứ tự mảng thì r01/r10 thắng, VND thành 75000 và USD thành 10000. Sự nhạy với thứ tự là phản chứng cho mô hình sai; không phải lời khẳng định SAP tùy ý chọn một dòng.

Không chạy đi chạy lại tải cho đến khi tổng “đẹp”. Nếu chưa chốt K, thay thứ tự chỉ thay biểu hiện sai.

### 6.2. Thiếu item nhưng SUM giữ được tổng

Mô hình sai thứ hai gộp amount theo khóa rút gọn và currency, nhưng lấy channel của dòng cuối. Điều kiện giữ currency riêng ngăn cộng chéo đơn vị; nó không sửa được grain hoặc channel.

| document | currency | amountMinor sau SUM | channel được giữ |
|---|---|---:|---|
| 9001 | VND | 140000 | STORE |
| 9002 | VND | 0 | ONLINE |
| 9003 | VND | -25000 | STORE |
| 9004 | USD | 8000 | STORE |

| C, báo cáo sai | Tổng amountMinor | Tổng đúng | Sai lệch |
|---|---:|---:|---:|
| VND / ONLINE | 0 | 100000 | -100000 |
| VND / STORE | 115000 | 15000 | +100000 |
| USD / ONLINE | 0 | 10000 | -10000 |
| USD / STORE | 8000 | -2000 | +10000 |

Cả VND 115000 và USD 8000 vẫn khớp. Tuy nhiên danh tính sáu item bị thay bằng bốn nhóm; kênh bị sai và đóng góp nguồn không thể phục hồi từ riêng bốn dòng này.

Một bảng tổng hợp document có thể là sản phẩm hợp lệ nếu được thiết kế như thế, dùng số đo cộng được và giữ bridge đóng góp cần thiết. Nhưng giữ một channel tùy chọn cho document có nhiều channel rồi gọi nó là báo cáo theo kênh là sai. Bài không cấm tổng hợp; bài yêu cầu khai báo rõ đã đổi grain và còn trả lời được câu hỏi nào.

### 6.3. Hai lỗi nữa cùng qua được tổng

- Tăng r01 thêm 5000 và giảm r02 đi 5000: số dòng, K và mọi tổng theo currency giữ nguyên; payload hai K sai.
- Bỏ r08 bằng zero: tổng tiền giữ nguyên nhưng thiếu một K; chỉ kiểm SUM sẽ không thấy.

Nếu chỉ đếm DISTINCT document cũng không cứu được: cohort C luôn có bốn document. Cần so cả số item và tập full K. Không có một con số tổng hợp duy nhất thay thế toàn bộ đối chiếu.

## 7. Cập nhật phải tìm đúng K trước khi tính lại nhóm

Batch tổng hợp B1 có bốn sự kiện. K dưới đây tham chiếu nguyên vẹn K của dòng ở B0; chỉ event e4 tạo K mới.

| E | Mode lab | K tham chiếu | version mới | Payload mới hoặc tác động |
|---|---|---|---:|---|
| e1 | AFTER | r01 | 2 | VND 120000, STORE |
| e2 | AFTER | r02 | 2 | VND 20000, ONLINE |
| e3 | DELETE | r09 | 2 | Xóa K; không có amount/channel |
| e4 | AFTER | r13: A/100/2000/2026/9006/001/0L | 1 | VND 10000, ONLINE |

Cặp r01+r02 có tổng 140000 cả trước lẫn sau cập nhật, nhưng phân bổ đổi từ ONLINE 100000/STORE 40000 sang ONLINE 20000/STORE 120000. Chỉ so tổng document sẽ bỏ sót thay đổi quan trọng với báo cáo kênh.

Xóa r09 có amount −25000 làm tổng hiện trạng VND **tăng** 25000. Xóa dòng âm khác với đặt amount=0: hành vi đầu xóa danh tính, hành vi sau giữ một dòng zero. r08 vẫn hiện hữu sau toàn batch.

| Cut | Dòng hiện hữu | VND | USD-cent |
|---|---:|---:|---:|
| B0 | 12 | 235000 | 8000 |
| Sau e1 | 12 | 255000 | 8000 |
| Sau e2 | 12 | 235000 | 8000 |
| Sau e3 | 11 | 260000 | 8000 |
| Sau e4 = B1 | 12 | 270000 | 8000 |

B1 gồm r01, r02, r03, r04, r05, r06, r07, r08, r10, r11, r12, r13. So với B0: changed=2, missing=1, extra=1 theo K; đó là thay đổi dự kiến của batch, không phải kết luận mất dữ liệu. Khi kiểm ứng viên B1 phải so với **expected B1 độc lập**, lúc đó yêu cầu missing/extra/changed/duplicate đều bằng 0.

Trong lab, giao lại đúng bốn E cùng payload trả DUPLICATE và không tăng trạng thái. Cùng E nhưng payload khác là xung đột. E mới mà cùng version K đã biết cũng không được tùy tiện nhận như ảnh mới.

## 8. Oracle tự chứa chỉ chạy trong bộ nhớ

Oracle dưới đây có ba mục đích: phản chứng khóa rút gọn, kiểm cập nhật theo full K và chứng minh bộ đối chiếu bắt được lỗi ngay cả khi tổng vẫn đúng. Expected B1 được ghi thành literal riêng; không lấy output của hàm apply để tự làm số chuẩn.

Mô hình cho phép AFTER và DELETE theo hợp đồng lab. Nó không chuyển tên mode thành record mode SAP. Batch xử lý trên bản sao; tính nguyên tử trong bộ nhớ này không chứng minh transaction của SAP. Giới hạn release, datatype vật lý, precision, serialization, quyền và độ bền vẫn chưa kiểm.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, label) {
  assert.ok(value, label); checks++;
}
function eq(a,b,label) {
  assert.deepEqual(a,b,label); checks++;
}
function fail(code) { throw new Error(code); }
function mustThrow(code, fn, label) {
  let got = "NO_ERROR";
  try { fn(); } catch(e) { got = e.message; }
  eq(got,code,label);
}
const copy = x => structuredClone(x);
const F = ["source","client","company","year","document","item","ledger"];
function key(k) {
  if (!Array.isArray(k) || k.length !== 7 ||
      ![0,1,2,3,4,5,6].every(i =>
        Object.prototype.hasOwnProperty.call(k,i) &&
        typeof k[i] === "string" && k[i].length > 0 &&
        k[i].trim() === k[i])) fail("KEY");
  if (!/^[0-9]{3}$/.test(k[1]) ||
      !/^[0-9]{4}$/.test(k[2]) ||
      !/^[0-9]{4}$/.test(k[3]) ||
      !/^[0-9]{4}$/.test(k[4]) ||
      !/^[0-9]{3}$/.test(k[5])) fail("KEY_DOMAIN");
  return JSON.stringify(k);
}
function value(r) {
  key(r.k);
  if (typeof r.currency !== "string" ||
      !["VND","USD"].includes(r.currency)) fail("CURRENCY");
  if (!Number.isSafeInteger(r.amount)) fail("AMOUNT");
  if (!["ONLINE","STORE"].includes(r.channel)) fail("CHANNEL");
  if (!Number.isSafeInteger(r.version) || r.version < 1) fail("VERSION");
}
function R(id,k,currency,amount,channel,version=1) {
  const r={id,k,currency,amount,channel,version};
  value(r); return r;
}
const baseline = [
R("r01",["A","100","1000","2026","9001","001","0L"],"VND",100000,"ONLINE"),
R("r02",["A","100","1000","2026","9001","002","0L"],"VND",40000,"STORE"),
R("r03",["A","100","2000","2026","9001","001","0L"],"VND",60000,"ONLINE"),
R("r04",["B","100","1000","2026","9001","001","0L"],"VND",20000,"STORE"),
R("r05",["A","200","1000","2026","9001","001","0L"],"VND",30000,"ONLINE"),
R("r06",["A","100","1000","2025","9001","001","0L"],"VND",-10000,"STORE"),
R("r07",["A","100","1000","2026","9001","001","2L"],"VND",15000,"ONLINE"),
R("r08",["A","100","1000","2026","9002","001","0L"],"VND",0,"ONLINE"),
R("r09",["A","100","1000","2026","9003","001","0L"],"VND",-25000,"STORE"),
R("r10",["A","100","1000","2026","9004","001","0L"],"USD",10000,"ONLINE"),
R("r11",["A","100","1000","2026","9004","002","0L"],"USD",-2000,"STORE"),
R("r12",["A","100","2000","2026","9005","001","0L"],"VND",5000,"STORE")
];
const expectedB1 = [
R("r01",["A","100","1000","2026","9001","001","0L"],"VND",120000,"STORE",2),
R("r02",["A","100","1000","2026","9001","002","0L"],"VND",20000,"ONLINE",2),
R("r03",["A","100","2000","2026","9001","001","0L"],"VND",60000,"ONLINE"),
R("r04",["B","100","1000","2026","9001","001","0L"],"VND",20000,"STORE"),
R("r05",["A","200","1000","2026","9001","001","0L"],"VND",30000,"ONLINE"),
R("r06",["A","100","1000","2025","9001","001","0L"],"VND",-10000,"STORE"),
R("r07",["A","100","1000","2026","9001","001","2L"],"VND",15000,"ONLINE"),
R("r08",["A","100","1000","2026","9002","001","0L"],"VND",0,"ONLINE"),
R("r10",["A","100","1000","2026","9004","001","0L"],"USD",10000,"ONLINE"),
R("r11",["A","100","1000","2026","9004","002","0L"],"USD",-2000,"STORE"),
R("r12",["A","100","2000","2026","9005","001","0L"],"VND",5000,"STORE"),
R("r13",["A","100","2000","2026","9006","001","0L"],"VND",10000,"ONLINE")
];
const byId = id => copy(baseline.find(r=>r.id===id));
const events = [
{event:"e1",mode:"AFTER",k:byId("r01").k,version:2,
 currency:"VND",amount:120000,channel:"STORE"},
{event:"e2",mode:"AFTER",k:byId("r02").k,version:2,
 currency:"VND",amount:20000,channel:"ONLINE"},
{event:"e3",mode:"DELETE",k:byId("r09").k,version:2},
{event:"e4",mode:"AFTER",
 k:["A","100","2000","2026","9006","001","0L"],version:1,
 currency:"VND",amount:10000,channel:"ONLINE"}
];
const sorted = m => [...m].sort(([a],[b])=>a.localeCompare(b));
function control(rows) {
  const m=new Map();
  for(const r of rows) {
    value(r);
    const a=m.get(r.currency)||{count:0,sum:0};
    a.count++; a.sum+=r.amount; m.set(r.currency,a);
  }
  return Object.fromEntries(sorted(m));
}
function groups(rows) {
  const m=new Map();
  for(const r of rows) {
    value(r);
    const g=JSON.stringify([r.currency,r.channel]);
    const a=m.get(g)||{count:0,sum:0};
    a.count++; a.sum+=r.amount; m.set(g,a);
  }
  return Object.fromEntries(sorted(m));
}
function projected(k,drop) {
  key(k); return JSON.stringify(k.filter((_,i)=>i!==drop));
}
function collisionGroups(rows,drop) {
  const m=new Map();
  for(const r of rows) {
    const q=projected(r.k,drop);
    if(!m.has(q)) m.set(q,[]);
    m.get(q).push(r.id);
  }
  return {distinct:m.size,collisions:[...m.values()].filter(a=>a.length>1)};
}
function shortOverwrite(rows) {
  const m=new Map();
  for(const r of rows) m.set(projected(r.k,5),copy(r));
  return [...m.values()];
}
function shortSumLastChannel(rows) {
  const m=new Map();
  for(const r of rows) {
    const q=projected(r.k,5);
    if(!m.has(q)) m.set(q,{currency:r.currency,amount:0,channel:r.channel});
    const a=m.get(q);
    if(a.currency!==r.currency) fail("MIXED_CURRENCY");
    a.amount+=r.amount; a.channel=r.channel;
  }
  return [...m.values()];
}
function looseTotals(rows) {
  const m=new Map();
  for(const r of rows) m.set(r.currency,(m.get(r.currency)||0)+r.amount);
  return Object.fromEntries(sorted(m));
}
const C=baseline.filter(r=>
  r.k[0]==="A" && r.k[1]==="100" && r.k[2]==="1000" &&
  r.k[3]==="2026" && r.k[6]==="0L");
eq(baseline.length,12,"B0 rows");
eq(new Set(baseline.map(r=>key(r.k))).size,12,"B0 full K");
eq(control(baseline),{USD:{count:2,sum:8000},VND:{count:10,sum:235000}},"B0 controls");
eq(control(C),{USD:{count:2,sum:8000},VND:{count:4,sum:115000}},"C controls");
const expectedDistinct=[11,11,11,11,7,10,11];
for(let i=0;i<7;i++)
  eq(collisionGroups(baseline,i).distinct,expectedDistinct[i],"drop "+F[i]);
eq(collisionGroups(baseline,5).collisions,[["r01","r02"],["r10","r11"]],"item collisions");
eq(looseTotals(shortOverwrite(C)),{USD:-2000,VND:15000},"bad overwrite");
eq(looseTotals(shortOverwrite([...C].reverse())),{USD:10000,VND:75000},"order effect");
const badSum=shortSumLastChannel(C);
eq(badSum.length,4,"lost item grain");
eq(looseTotals(badSum),{USD:8000,VND:115000},"same totals yet wrong grain");
eq(groups(C),{
 '["USD","ONLINE"]':{count:1,sum:10000},
 '["USD","STORE"]':{count:1,sum:-2000},
 '["VND","ONLINE"]':{count:2,sum:100000},
 '["VND","STORE"]':{count:2,sum:15000}
},"correct C report");
eq(badSum.filter(r=>r.currency==="VND"&&r.channel==="STORE")
 .reduce((a,r)=>a+r.amount,0),115000,"wrong VND STORE");
eq(badSum.filter(r=>r.currency==="USD"&&r.channel==="STORE")
 .reduce((a,r)=>a+r.amount,0),8000,"wrong USD STORE");
function state(rows) {
  const s={rows:new Map(),versions:new Map(),seen:new Map()};
  for(const r of rows) {
    value(r); const k=key(r.k);
    if(s.rows.has(k)) fail("BASE_DUPLICATE");
    s.rows.set(k,copy(r)); s.versions.set(k,r.version);
  }
  return s;
}
function fingerprint(s) {
  return JSON.stringify([sorted(s.rows),sorted(s.versions),sorted(s.seen)]);
}
function one(s,e) {
  if(!e || typeof e.event!=="string" || !e.event) fail("EVENT");
  const k=key(e.k);
  if(!["AFTER","DELETE"].includes(e.mode)) fail("MODE");
  const names=e.mode==="AFTER"
    ?["event","mode","k","version","currency","amount","channel"]
    :["event","mode","k","version"];
  if(Object.keys(e).sort().join("|")!==names.sort().join("|")) fail("SHAPE");
  if(!Number.isSafeInteger(e.version)||e.version<1) fail("VERSION");
  if(e.mode==="AFTER") value(e);
  const sig=JSON.stringify([e.mode,e.k,e.version,e.currency,e.amount,e.channel]);
  if(s.seen.has(e.event)) {
    if(s.seen.get(e.event)!==sig) fail("EVENT_CONFLICT");
    return "DUPLICATE";
  }
  const oldVersion=s.versions.get(k)||0;
  if(e.version!==oldVersion+1) fail("VERSION_SEQUENCE");
  if(e.mode==="DELETE"&&!s.rows.has(k)) fail("DELETE_ABSENT");
  if(e.mode==="AFTER") {
    const id=s.rows.get(k)?.id || "r13";
    s.rows.set(k,{id,k:copy(e.k),currency:e.currency,
      amount:e.amount,channel:e.channel,version:e.version});
  } else s.rows.delete(k);
  s.versions.set(k,e.version); s.seen.set(e.event,sig);
  return "APPLIED";
}
function batch(s,es) {
  const next=copy(s); const outcomes=[];
  for(const e of es) outcomes.push(one(next,e));
  return {next,outcomes};
}
const payload = r=>JSON.stringify([r.currency,r.amount,r.channel,r.version]);
function diff(actual,expected) {
  const index=rows=>{
    const m=new Map();
    for(const r of rows) {
      value(r); const k=key(r.k);
      if(!m.has(k))m.set(k,[]);
      m.get(k).push(r);
    }
    return m;
  };
  const a=index(actual), b=index(expected);
  if([...b.values()].some(x=>x.length!==1)) fail("EXPECTED_DUPLICATE");
  return {
    missing:[...b.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!b.has(k)).length,
    changed:[...b].filter(([k,rs])=>a.has(k)&&
      a.get(k).some(r=>payload(r)!==payload(rs[0]))).length,
    duplicates:[...a.values()].reduce((n,rs)=>n+rs.length-1,0)
  };
}
const clean={missing:0,extra:0,changed:0,duplicates:0};
const s0=state(baseline), fp0=fingerprint(s0);
let current=s0;
const cuts=[
 {USD:{count:2,sum:8000},VND:{count:10,sum:255000}},
 {USD:{count:2,sum:8000},VND:{count:10,sum:235000}},
 {USD:{count:2,sum:8000},VND:{count:9,sum:260000}},
 {USD:{count:2,sum:8000},VND:{count:10,sum:270000}}
];
for(let i=0;i<events.length;i++) {
  const r=batch(current,[events[i]]);
  eq(r.outcomes,["APPLIED"],"event "+i);
  current=r.next;
  eq(control([...current.rows.values()]),cuts[i],"cut "+i);
}
const finalRows=[...current.rows.values()];
eq(diff(finalRows,expectedB1),clean,"full-row independent B1");
eq(diff(finalRows,baseline),{missing:1,extra:1,changed:2,duplicates:0},"expected B0 to B1");
eq(fingerprint(s0),fp0,"B0 unchanged");
const replay=batch(current,events);
eq(replay.outcomes,["DUPLICATE","DUPLICATE","DUPLICATE","DUPLICATE"],"replay");
eq(fingerprint(replay.next),fingerprint(current),"replay no mutation");
eq(finalRows.find(r=>r.id==="r08").amount,0,"zero kept");
ok(!current.rows.has(key(byId("r09").k)),"negative row deleted");
const offset=copy(expectedB1);
offset[0].amount+=5000; offset[1].amount-=5000;
eq(control(offset),control(expectedB1),"offset controls same");
eq(diff(offset,expectedB1),{missing:0,extra:0,changed:2,duplicates:0},"offset caught");
const omitZero=expectedB1.filter(r=>r.id!=="r08");
eq(looseTotals(omitZero),looseTotals(expectedB1),"zero totals same");
eq(diff(omitZero,expectedB1),{missing:1,extra:0,changed:0,duplicates:0},"zero caught");
const substituted=copy(expectedB1);
substituted[7].k[4]="9999";
eq(control(substituted),control(expectedB1),"substitution controls same");
eq(diff(substituted,expectedB1),{missing:1,extra:1,changed:0,duplicates:0},"substitution caught");
eq(diff([...expectedB1,copy(expectedB1[7])],expectedB1),
 {missing:0,extra:0,changed:0,duplicates:1},"duplicate zero caught");
const newAfter=()=>({event:"n1",mode:"AFTER",k:byId("r01").k,
 version:3,currency:"VND",amount:120001,channel:"STORE"});
function negative(e,code,label) {
  const before=fingerprint(current);
  mustThrow(code,()=>batch(current,[e]),label);
  eq(fingerprint(current),before,label+" unchanged");
}
let e=newAfter(); e.k[5]=1; negative(e,"KEY","numeric item");
e=newAfter(); e.k[2]=""; negative(e,"KEY","blank company");
e=newAfter(); delete e.k[3]; negative(e,"KEY","sparse key");
e=newAfter(); e.k.pop(); negative(e,"KEY","short key");
e=newAfter(); e.currency=["VND"]; negative(e,"CURRENCY","currency array");
e=newAfter(); e.amount=Number.MAX_SAFE_INTEGER+1; negative(e,"AMOUNT","unsafe amount");
e=newAfter(); e.channel="UNKNOWN"; negative(e,"CHANNEL","unknown channel");
e=newAfter(); e.version=2; negative(e,"VERSION_SEQUENCE","same version");
e=newAfter(); e.version=5; negative(e,"VERSION_SEQUENCE","version gap");
e=newAfter(); e.extra="x"; negative(e,"SHAPE","unexpected field");
e=copy(events[0]); e.amount=999; negative(e,"EVENT_CONFLICT","conflicting replay");
e={event:"n2",mode:"DELETE",k:byId("r09").k,version:3};
negative(e,"DELETE_ABSENT","already absent");
e={event:"n3",mode:"DELETE",k:byId("r01").k,version:3,amount:0};
negative(e,"SHAPE","delete with amount");
e=newAfter(); e.mode="SUM"; negative(e,"MODE","unknown mode");
const before=fingerprint(current);
const valid=newAfter(), invalid=newAfter();
invalid.event="n4"; invalid.amount=NaN;
mustThrow("AMOUNT",()=>batch(current,[valid,invalid]),"batch atomic");
eq(fingerprint(current),before,"failed batch unchanged");
const requestAsKey=[
 {k:JSON.stringify([byId("r01").k,"REQ1"]),amount:100000},
 {k:JSON.stringify([byId("r01").k,"REQ2"]),amount:120000}
];
eq(new Set(requestAsKey.map(r=>r.k)).size,2,"request changes grain");
eq(requestAsKey.reduce((a,r)=>a+r.amount,0),220000,"append is not current120000");
console.log(JSON.stringify({
 checks,baselineRows:baseline.length,finalRows:finalRows.length,
 fullFinal:control(finalRows),cohortBadSum:looseTotals(badSum),
 applied:4,replay:4,negativeEvents:14
},null,2));
```


### 8.1. Kết quả và ý nghĩa của 73 kiểm tra

Oracle in ra 73 kiểm tra PASS trên Node.js trong bộ nhớ: B0/B1 đều 12 dòng, B1 có VND 270000 và USD 8000 cent; bốn sự kiện APPLIED, bốn replay DUPLICATE. Có 14 event âm bị từ chối và một batch chứa phần đầu hợp lệ rồi phần sau sai để kiểm đầu vào không đổi khi batch thất bại.

| Nhóm kiểm tra | Bằng chứng tạo ra | Chưa chứng minh |
|---|---|---|
| Full K baseline | 12 danh tính khác nhau và profile bỏ từng trường | Không có va chạm ở dữ liệu nguồn khác |
| C thiếu item | SUM tiền theo currency khớp nhưng grain/nhóm sai | Thuật toán SUM đó là cấu hình SAP hợp lệ |
| AFTER/DELETE theo full K | Đúng ảnh cuối tại B1, r08 zero giữ, r09 vắng | Provider thật phát đủ ảnh hoặc delete |
| Replay | Bốn E giống nhau không đổi rows/versions/seen | Delivery thực tế có cùng bảo đảm |
| Diff độc lập | Bắt bù trừ, mất zero, đổi K và duplicate zero | Độ đầy đủ của extract thật |
| Schema âm | Reject key thiếu/sai kiểu, currency array, unsafe amount, mode/shape lạ | Toàn bộ datatype/conversion SAP |
| Batch lỗi | Không sửa state đầu vào | Transaction, rollback hoặc phục hồi SAP |

73 là số assertion của bản mã này, không phải số case nghiệp vụ trong SAP. Bốn control trung gian được kê trước. Expected B1 giữ đầy đủ payload của từng K. Ca bù trừ được kiểm bằng diff, không dùng chính SUM để xác nhận SUM.

Hàm key serialize mảng thành JSON để giữ ranh giới các thành phần, không nối mã bằng một dấu có thể xuất hiện trong dữ liệu mà không escape. Guard kiểm đủ bảy index riêng, tránh array có slot khuyết bị bỏ qua khi duyệt. Đây là lựa chọn của lab, không phải khuyến nghị thay datatype hay tạo key string trong SAP.

Các số tổng dùng Number vì mọi giá trị fixture và tổng đều nằm trong phạm vi nguyên an toàn. Ngoài fixture cần thiết kế precision, scale, overflow và phép cộng phù hợp, không áp nguyên mã này cho số tiền sản xuất. ID r13 trong hàm chỉ là nhãn trình bày cho đúng một dòng mới đã kê; không phải thuật toán cấp danh tính nghiệp vụ.

### 8.2. Thứ tự kiểm tra quyết định chất lượng kết luận

Nếu kiểm SUM trước rồi dừng khi khớp, hai phản chứng quan trọng sẽ bị bỏ qua. Một thứ tự hợp lý cho hồ sơ này là:

1. Xác nhận scope/cut và baseline độc lập.
2. Kiểm schema, grain, namespace và tính duy nhất của K.
3. So missing/extra/duplicate trước khi đọc tổng tiền.
4. So payload từng K và version theo hợp đồng.
5. Kiểm nhóm theo chiều báo cáo và currency.
6. Kiểm số tổng để phát hiện sai lệch ở mức tổng hợp.
7. Đọc bằng chứng quyền, provider, activation và lớp báo cáo trước khi tuyên bố vận hành.

Thứ tự không biến một checklist thành chứng nhận tuyệt đối. Ví dụ snapshot nguồn thiếu partition vẫn có thể tự khớp trên phần dữ liệu đã nhận. Phải có manifest/phạm vi độc lập chứng minh tính đầy đủ, không lấy row count của chính extract làm expected.

## 9. Định vị tầng làm mất danh tính

Không quy mọi sai lệch cho định nghĩa aDSO. Theo đường nguồn → mapping → persistence → mô hình báo cáo → Query, giữ một bảng kiểm cho từng biên.

| Biên | Cần so | Nếu lỗi xuất hiện lần đầu tại đây |
|---|---|---|
| Provider/đầu vào | K, miền, scope, cut và đầy đủ partition | Cần xác minh nguồn/hợp đồng extract; chưa kết luận đích |
| Sau mapping | Full K trước/sau, conversion, rỗng, nhân dòng | Có thể mất trường, ép kiểu hoặc lookup không duy nhất |
| Current state logic | Một K một trạng thái, đúng ảnh và version | Có thể sai K hoặc diễn giải mode/cập nhật |
| CompositeProvider logic | Grain sau join/union, provenance nguồn | Có thể fan-out, lọc hoặc gộp namespace |
| Query/report | Filter, currency, chiều nhóm, cách đếm | Có thể so hai câu hỏi khác nhau dù dưới kho đúng |

Một phép join 1:n có thể nhân r01 thành hai dòng mà K aDSO không hề thiếu. Một union có thể nhập hai hệ nguồn nhưng bỏ source. Một filter có thể bỏ r08 zero. Ba hiện tượng này có thể cùng làm row count khác, nhưng cách tìm nguyên nhân không giống nhau.

Nếu một bảng fact có 12 K đúng mà sau join có 13 dòng, hãy kiểm số lần xuất hiện của từng K và phía tham chiếu trước khi sửa khóa fact. Không thêm request hay text language vào K fact chỉ để giải quyết fan-out của join. Nếu ngôn ngữ là chiều hợp lệ của text, cần chốt đúng ngôn ngữ/chính sách fallback ở lớp kết hợp, không biến một fact thành nhiều bản sao không có giải thích.

### 9.1. Các phép đếm không đồng nghĩa

- Số lần nhận đo vận chuyển.
- Số E mới đo sự kiện theo hợp đồng.
- Số full K đo đối tượng ở grain đã kê.
- Số document là số đầu chứng từ, có thể nhỏ hơn số item.
- Số nhóm currency/channel là số ô báo cáo.
- Số source contributions đo đường truy vết của tổng hợp.

Ở cohort C, sáu item, bốn document và bốn ô currency/channel đều là con số đúng nhưng có nghĩa khác nhau. Đổi nhãn “records” thành “documents” không hợp thức hóa việc mất hai item trong persistence current state.

### 9.2. Phân quyền và scope không được bỏ qua

Một người chỉ được xem company 1000 có thể không có r03/r12 và dòng mới r13 thuộc company 2000. Đó là kết quả khác FULL có chủ ý, không tự là thiếu dữ liệu. Trước khi so, phải biết expected dành cho người xem nào và phạm vi được phép.

Bài không kiểm thử authorization SAP. Một extract hoặc log để điều tra không được dùng để mở rộng quyền xem. Hồ sơ đối chiếu thực tế chỉ nên chứa bằng chứng cần thiết, đúng người được phép và theo chính sách lưu giữ; không sao chép mọi chứng từ vào log “cho chắc”.

## 10. Đánh giá mức ảnh hưởng thay vì chỉ ghi “bị trùng”

Một báo cáo tác động nên mô tả đồng thời lỗi cấu trúc, sai lệch đo được và phần chưa biết.

### 10.1. Mẫu hồ sơ IMPACT-K7-v1

```text
Câu hỏi: current item và phân bổ tiền theo currency/channel.
Baseline: B0, dữ liệu tổng hợp gồm 12 full K.
Scope phản chứng: C = A/100/1000/2026/0L, 6 item.
K chuẩn lab: source/client/company/year/document/item/ledger.
K ứng viên: thiếu item.
Cơ chế A: overwrite cuối mảng, chỉ để phản chứng.
Kết quả A: 4 dòng; VND 15000, USD -2000 cent.
Cơ chế B: SUM tiền theo currency, channel lấy dòng cuối.
Kết quả B: 4 nhóm document; VND 115000 và USD 8000 vẫn khớp.
Lỗi B: VND ONLINE 0/STORE 115000, USD ONLINE 0/STORE 8000.
Đối chiếu đúng: VND ONLINE 100000/STORE 15000;
               USD ONLINE 10000/STORE -2000.
Quyết định lab: FAIL ứng viên current-item và báo cáo theo channel.
SAP thật: CHƯA XÁC MINH provider, mapping, metadata, runtime và quyền.
```

Không gộp kết quả A và B thành một tổng sai lệch. Chúng là hai mô hình sai **độc lập**, không hai batch xảy ra nối tiếp. Cũng không gọi cả bốn dòng SUM là “bốn chứng từ còn lại” nếu đã chuyển grain sang document/currency.

### 10.2. Tỷ lệ cần có mẫu số và đơn vị

Với lỗi overwrite trên C:

- Mất hai full K trong sáu K: 2/6 = 33,33% theo số dòng fixture.
- VND thiếu 100000 trên chuẩn 115000: khoảng 86,96% theo tổng VND có dấu.
- USD từ +8000 thành −2000 cent: dấu tổng đổi.

Các tỷ lệ chỉ mô tả đúng mẫu này. Khi tổng có dấu gần zero do bù trừ âm/dương, phần trăm trên tổng có thể vô nghĩa hoặc rất lớn. Khi đó cần báo amount difference, số K sai, tổng trị tuyệt đối hoặc phân nhóm thích hợp kèm định nghĩa, không dùng một tỷ lệ đẹp để kết luận mức nghiêm trọng.

Với lỗi SUM ở C, tỷ lệ sai tổng currency bằng zero không có nghĩa không ảnh hưởng. Báo cáo kênh đã chuyển 100000 VND và 10000 USD-cent khỏi ONLINE sang STORE. Đánh giá cần bám câu hỏi sử dụng: tính hoa hồng theo kênh, đếm item hoặc truy vết chứng từ đều bị ảnh hưởng khác nhau.

### 10.3. Tách xác nhận khỏi giả thuyết

| Phát biểu | Loại kết luận | Cách ghi đúng |
|---|---|---|
| Bỏ item tạo hai nhóm va chạm trên B0 | Đã kiểm trên fixture | Kèm r01/r02, r10/r11 và profile |
| SUM vẫn khớp nhưng phân bổ kênh sai | Đã tính theo mô hình đã định nghĩa | Kèm bốn ô expected/actual |
| aDSO thật đang dùng K thiếu item | Chưa biết | Cần metadata đúng release/đối tượng |
| Mapping thật làm item rỗng | Giả thuyết điều tra | Cần bằng chứng trước/sau mapping |
| Sửa khóa sẽ phục hồi toàn bộ lịch sử | Không được suy | Cần nguồn còn đủ, quy trình và kiểm chứng riêng |
| Request xanh chứng minh báo cáo đúng | Không hợp lệ | Chỉ là một trạng thái kỹ thuật cần đặt trong scope |

## 11. Hướng xử lý thiết kế mà không tự sửa hệ thống

Khi xác nhận K ứng viên thiếu, bước hợp lý là chuẩn bị một đề xuất có thể kiểm lại, không tự đổi metadata hoặc nạp lại dữ liệu thật.

1. Giữ nguyên bằng chứng scope/cut, profile và ảnh hưởng của bản thiết kế hiện tại.
2. Xác định grain mà người dùng thực sự cần: current item, lịch sử thay đổi hay bảng tổng hợp.
3. Lập K đề xuất cùng lý do cho từng thành phần; giữ riêng thuộc tính thay đổi.
4. Kiểm mapping có truyền đủ giá trị và giữ định dạng, namespace, kiểu/miền.
5. Xác định liệu bản current đã mất thông tin còn có thể đối chiếu với một nguồn đầy đủ, được phép sử dụng.
6. Lập kế hoạch kiểm chứng dữ liệu sau thay đổi bằng expected độc lập và các ca âm.
7. Ghi nhu cầu phê duyệt, rollback/phục hồi, ảnh hưởng downstream và người chịu trách nhiệm trước triển khai.

Không nói “thêm item là xong” nếu item đã bị mất trước persistence. Thay định nghĩa khóa không tự làm xuất hiện item cũ. Một request mới cũng không tự khôi phục dòng đã bị ghi đè. Nếu nguồn không còn snapshot hay lịch sử cần thiết, hồ sơ phải ghi rõ phần không thể tái dựng thay vì phân bổ lại amount bằng tỷ lệ đoán.

Tài liệu SAP có quy trình modeling fields/keys và các giới hạn theo release. Trang Adding Fields được dẫn ở cuối là tài liệu 2021, chỉ làm căn cứ rằng trường/InfoObject và khóa là phần định nghĩa mô hình; bài không lấy vị trí nút hoặc quy trình đó làm hướng dẫn sửa đối tượng đang có dữ liệu. [SAP Help: Adding Fields, phiên bản 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cd94393d226c4ecf914fe61a6ab0edc1.html?version=2021.00)

### 11.1. Ba “cách sửa” thường làm vấn đề nặng hơn

**Thêm amount/channel vào K current item.** Khi r01 đổi amount và channel, ảnh mới thành K mới. Cả ảnh cũ và mới có thể cùng được tính. Muốn giữ lịch sử là nhu cầu hợp lệ khác, phải thêm version/hiệu lực với câu hỏi báo cáo rõ ràng, không giả đó là current state.

**Thêm request vào K.** r01 ở hai request có amount 100000 và 120000 sẽ thành hai dòng với tổng 220000, trong khi câu hỏi current cần 120000. Tọa độ vận chuyển hữu ích cho trace, không thay danh tính nghiệp vụ.

**Bật Unique Data Records để xử lý cập nhật.** Tùy chọn này có điều kiện về khóa không lặp; nó không phải phương pháp nhận diện hai item bị gộp hoặc diễn giải lại after-image. Cần đối chiếu hành vi đúng với modeling option và release, không coi một cờ hiệu năng là dedup nghiệp vụ. [SAP Help: Standard DataStore Object, tài liệu hiển thị 2023 SPS09 khi tra cứu](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

### 11.2. Một ngoại lệ quan trọng: mô hình tổng hợp được chấp thuận

Nếu sản phẩm dữ liệu chỉ cần công ty–tháng–currency, có thể không giữ item ngay ở lớp đó. Nhưng cần nêu:

- Grain mới, số đo nào cộng được và chiều nào còn/không còn.
- Không gán channel đơn lẻ cho nhóm chứa nhiều channel.
- Cách truy vết tới dữ liệu chi tiết được phép nếu nghiệp vụ cần.
- Điều kiện cập nhật/đảo/xóa từ nguồn và tính đúng qua cut.
- Không tuyên bố lớp tổng hợp chứa full item để rồi dùng nó kiểm đầy đủ chứng từ.

Đánh giá “thiếu K” luôn gắn với lời hứa của mô hình. Một aggregate đúng không trở thành sai chỉ vì ít dòng; nó sai khi bị dùng như current-item hoặc mang thuộc tính không đại diện.

## 12. Sản phẩm mẫu: hồ sơ đánh giá đầu-cuối IMPACT-K7-v1

### 12.1. Bối cảnh và gói đầu vào đã chốt

Nhóm phân tích giả lập cần biết liệu mô hình current item có thể cung cấp báo cáo tiền theo channel. Nhóm chỉ có B0 với 12 full K, batch e1–e4 và mô hình ứng viên bỏ item. Không có metadata hay kết quả aDSO thật. Người rà soát phải trả lại một hồ sơ có thể tái tính, không phải quyết định sửa hoặc nạp lại hệ thống.

Đầu vào là bảng B0 ở mục 5, scope C gồm sáu item và hợp đồng AFTER/DELETE của mục 7. Expected B1 là literal độc lập trong oracle; kết quả overwrite và SUM thiếu item được đánh giá riêng trên C tại B0. Việc tách scope/cut này ngăn lấy tổng FULL tại B1 để bênh vực một ứng viên sai trên C tại B0.

### 12.2. Hồ sơ hoàn chỉnh để người khác rà soát

| Trường hồ sơ | Nội dung IMPACT-K7-v1 | Bằng chứng và giới hạn |
|---|---|---|
| Câu hỏi | Còn đúng current item và đúng tiền theo currency/channel không? | Không đổi câu hỏi thành tổng document giữa lúc rà soát |
| Grain và K chuẩn | Một item hiện hành; source/client/company/year/document/item/ledger | K7 áp dụng fixture, không áp đặt cho mọi provider SAP |
| Baseline | B0 FULL: 12 K; VND235000 và USD8000 cent | Có r08 zero, r06/r09/r11 âm; không cộng chéo currency |
| Scope phản chứng | C tại B0: r01/r02/r08/r09/r10/r11, sáu full K | VND115000 và USD8000 cent; bốn document, bốn ô nhóm |
| Sai cấu trúc đã chứng minh | Bỏ item tạo hai collision r01/r02 và r10/r11 | Full K còn sáu, K rút gọn chỉ còn bốn trong C |
| Ứng viên A | Overwrite cuối mảng: bốn dòng, VND15000/USD−2000 cent | Thiếu VND100000/USD10000 cent; đảo thứ tự ra kết quả khác |
| Ứng viên B | SUM theo document/currency: bốn nhóm, VND115000/USD8000 cent | Tổng đúng nhưng bốn ô channel sai như bảng dưới |
| Hậu kiểm cập nhật chuẩn | B1: 12 K, VND270000/USD8000 cent | r01/r02 đổi payload, r09 vắng, r13 mới, r08 zero còn |
| Đối chiếu B1 | missing=0/extra=0/changed=0/duplicates=0 với expected B1 | So đủ currency/amount/channel/version, không so ngược với B0 |
| Kết luận lab | FAIL A và B cho current-item/báo cáo kênh; PASS bộ kiểm logic | 73 assertions phát hiện đúng các phản chứng, không chứng nhận SAP |
| Đề xuất có điều kiện | Rà K7 và mapping; giữ thuộc tính thay đổi ngoài K current | Chỉ đề xuất; chưa được coi là đã thay đổi hoặc phục hồi dữ liệu |
| Trách nhiệm bằng chứng | Vai trò giả lập: chủ dữ liệu xác nhận grain; người mô hình hóa xác minh mapping; người rà soát đối chiếu | Chấp thuận thực tế, owner thật và kế hoạch thay đổi còn PENDING |
| Ngoài phạm vi | Provider/release, metadata, quyền, runtime, hiệu năng và nguồn đủ để tái dựng | Tất cả CHƯA XÁC MINH, không mở kết nối hoặc lấy thêm dữ liệu thật |

Ma trận tác động của ứng viên B trên **C tại B0**, đơn vị VND đồng hoặc USD cent:

| Currency/channel | Expected | Actual SUM thiếu item | Actual − Expected |
|---|---:|---:|---:|
| VND/ONLINE | 100000 | 0 | -100000 |
| VND/STORE | 15000 | 115000 | 100000 |
| USD/ONLINE | 10000 | 0 | -10000 |
| USD/STORE | -2000 | 8000 | 10000 |

Mỗi currency có tổng sai lệch bằng zero nhưng không ô nào đúng. Vì vậy không nghiệm thu báo cáo channel, không gọi sai lệch zero là “không có tác động”, cũng không cộng hai nhóm sai lệch khác currency thành một khoản tiền.

### 12.3. Vì sao chọn thiết kế hồ sơ này?

1. **Khóa gắn grain trước phép cộng.** Cặp collision chứng minh đúng lỗi danh tính; tăng số cột tùy tiện hoặc thêm request không giải quyết lời hứa current item.
2. **Baseline không lấy từ ứng viên.** B0, expected B1 và bốn ô nhóm là các điểm neo riêng; sửa expected theo actual sẽ làm mất khả năng phát hiện sai bù trừ.
3. **Tách hai mô hình sai và hai cut.** A/B phản chứng trên C/B0; e1–e4 kiểm lan truyền trên FULL/B1. Không trộn các kết quả độc lập thành một luồng nghiệp vụ tưởng tượng.
4. **Giữ payload và chiều nhóm cùng phép đếm.** Missing zero, thay K hoặc chuyển tiền giữa channel có thể qua SUM; đối chiếu nhiều lớp chỉ ra điều bị mất cụ thể.
5. **Tách logic khỏi quyền triển khai.** Hồ sơ đủ để rà thiết kế trong lab nhưng không chứng minh nguồn còn đủ để tái dựng, mapping thật sai hay người thực hiện được phép sửa.

### 12.4. Ngoại lệ và tiêu chí nghiệm thu

Nếu đầu vào thiếu một partition, khác filter/cut hoặc chỉ là phần company người xem được phép thấy, ghi HOLD đối với đối chiếu FULL; không gọi mọi K vắng là mất do khóa. Nếu sản phẩm được chấp thuận là aggregate document/currency, đánh giá theo hợp đồng mới, loại bỏ channel không đại diện và kiểm bridge đóng góp nếu được yêu cầu. Không đổi nhãn aggregate thành current item để bỏ qua collision.

Nếu tại aDSO logic mọi K/payload đúng nhưng sau join bị nhân, ghi giả thuyết ở biên join, không đề nghị thêm language/request vào K fact. Phần dữ liệu đã bị gộp mà không có nguồn chi tiết đủ/được phép thì ghi không thể chứng minh tái dựng; không chia lại tiền bằng phỏng đoán.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | B0 FULL và K7 | Profile từng thành phần bị bỏ | 12 full K; profile 11/11/11/11/7/10/11 khớp mục 5.2, cặp collision được giữ |
| AC2 | Sáu item C/B0 và ứng viên thiếu item | Tính overwrite và SUM riêng | A đạt bốn dòng/15000 VND/−2000 USD-cent; B đạt bốn nhóm/115000 VND/8000 USD-cent nhưng sai bốn ô channel; cả hai FAIL theo câu hỏi đã chốt |
| AC3 | B0 FULL và đúng e1–e4 | Kiểm ảnh cuối với expected B1 độc lập | 12 K, VND270000/USD8000 cent; r08 còn/r09 vắng/r13 có, bốn chỉ số diff đều zero |
| AC4 | B1 đúng, ba ứng viên offset/mất zero/thay K | Đối chiếu full row trước khi xem SUM | Lần lượt changed2, missing1 và missing1+extra1; không có PASS nhầm dù tổng tiền khớp |
| AC5 | Bốn E đã áp và được giao lại đúng | Tính batch trên bản sao | Bốn DUPLICATE, fingerprint không đổi; khác payload cùng E bị EVENT_CONFLICT |
| AC6 | Chưa có metadata/quyền/runtime hoặc phạm vi nguồn chưa đủ | Viết quyết định bàn giao | Chỉ kết luận lab; lớp thật ghi CHƯA XÁC MINH/HOLD tương ứng, không có khẳng định đã sửa/nạp lại SAP |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả trong bài | Hướng sửa trong hồ sơ |
|---|---|---|
| Chỉ đối chiếu SUM theo currency | Mô hình SUM thiếu item vẫn PASS nhầm | So full K, multiplicity, payload và nhóm |
| Dùng DISTINCT document làm số item | Sáu item C bị gọi là bốn record đúng | Đặt tên phép đếm và grain rõ |
| Gộp mọi source/client vì cùng mã chứng từ | r01/r04/r05 nhập nhầm danh tính | Giữ namespace hoặc bằng chứng harmonization có chủ ý |
| Cộng ảnh hiện trạng để tránh mất do overwrite | r01 hai ảnh thành 220000 | Chốt hợp đồng AFTER so với additive |
| Điền zero để thay xóa | r09 vẫn thành một K hiện hữu | Phân biệt mode DELETE với amount=0 |
| Bỏ r08 zero vì không ảnh hưởng tổng | SUM vẫn khớp, thiếu một K | So tập K và kiểm zero case |
| Chọn channel cuối sau SUM | Mất tiền ONLINE, tăng STORE giả | Giữ grain theo channel hoặc chốt aggregate không có channel giả |
| Sửa expected theo actual để hết lệch | Mất oracle độc lập | Đóng băng baseline theo bằng chứng, phiên bản hóa thay đổi |
| Thêm request/amount vào K để hết trùng | Đổi grain và cộng ảnh cũ mới | Giữ trace/version ngoài K current |
| Kết luận runtime SAP đã đúng vì oracle PASS | Vượt phạm vi kiểm chứng | Ghi rõ mô hình tổng hợp và bằng chứng chưa có |

Những hướng sửa ở bảng là đề xuất thiết kế và cách ghi hồ sơ, không là lệnh thay đổi SAP. Một lỗi mapping có thể đòi phương án khác lỗi nguồn; phải định vị tầng lỗi trước khi đề xuất triển khai.

## Bài thực hành

### Bài 1. Phản bác một khóa ngắn

Đầu vào là B0. Một thiết kế chỉ giữ company/year/document/item/ledger và bỏ source/client.

Hãy đưa hai cặp chứng từ chứng minh khóa không đủ. Tính số full K trong B0, rồi profile danh tính rút gọn tương ứng. Giải thích vì sao quan sát “trong một client chưa thấy trùng” không xác nhận thiết kế nhiều client.

Đầu ra: hai cặp, số full K và số khóa rút gọn, một kết luận có phạm vi.

### Bài 2. Phân biệt SUM đúng tổng với báo cáo đúng

Đầu vào là cohort C và mô hình shortSumLastChannel ở mục 6.2.

Tính bốn ô currency/channel, tổng từng currency và số dòng/grain của kết quả. Viết một câu trả lời cho người nói “tiền đã khớp nên có thể dùng báo cáo kênh”.

Đầu ra: bảng actual/expected/difference và quyết định.

### Bài 3. Xem xét phụ thuộc thứ tự

Đầu vào là C theo thứ tự gốc và thứ tự đảo, với overwrite cuối mảng trên K thiếu item.

Tính VND/USD của hai kết quả. Chỉ ra kết luận nào được phép rút ra và kết luận nào không được phép về runtime SAP.

Đầu ra: hai cặp tổng và hai câu phân biệt lab/runtime.

### Bài 4. Theo dõi cập nhật và dòng âm

Đầu vào là B0 và e1–e4.

Tính các cut, danh sách K vắng/thêm/đổi so B0 và kiểm r08. Tại sao e3 xóa r09 lại làm tổng VND tăng? Nếu thay e3 bằng AFTER amount=0 thì count khác thế nào?

Đầu ra: bảng năm cut, phân loại thay đổi và giải thích mode.

### Bài 5. Tạo ba ứng viên cùng tổng tiền

Đầu vào là expected B1 độc lập.

Tạo ba lỗi riêng: bù trừ r01/r02 ±5000; bỏ r08; đổi document r08 thành 9999 nhưng giữ các giá trị còn lại. Nêu control nào vẫn khớp và diff nào bắt được.

Đầu ra: ba bộ missing/extra/changed/duplicates và quyết định cho từng bộ.

### Bài 6. Phân loại sửa khóa và đổi grain

Đầu vào là ba đề xuất:

- A: thêm request vào K current item.
- B: bỏ item nhưng định nghĩa lại aggregate document/currency, không giữ channel đơn lẻ và có nguồn đóng góp phù hợp.
- C: giữ K7, sửa mapping đang làm item rỗng, có kế hoạch tái đối chiếu với nguồn được phép.

Phân loại phương án nào có thể là sản phẩm khác, phương án nào sai với current state và phương án nào chỉ là đề xuất chờ bằng chứng.

Đầu ra: ba quyết định có lý do, không có thao tác SAP.

### Bài 7. Đặt đúng lớp nguyên nhân

Đầu vào là báo cáo: aDSO logic có 12 K/payload đúng B1; sau phép join có 13 dòng, cùng một K xuất hiện hai lần; Query có 5 ô nhóm thay vì 4 theo thiết kế.

Có đủ bằng chứng kết luận K aDSO thiếu không? Cần giữ bằng chứng nào để kiểm phép join và nhóm Query? Vì sao thêm text language vào K fact có thể đổi vấn đề thay vì sửa?

Đầu ra: giả thuyết theo lớp, dữ kiện cần kiểm và kết luận chưa được phép.

### Bài 8. Viết hồ sơ tác động có ranh giới

Đầu vào là toàn bộ kết quả lab, chưa có metadata, provider, mapping hay runtime SAP thật.

Viết tối đa 15 dòng nêu grain, K chuẩn, scope/cut, mô hình sai, bằng chứng tổng vẫn khớp, lỗi phân bổ, số kiểm soát, quyết định lab và khả năng thật chưa xác minh.

Đầu ra không được có “đã sửa khóa”, “đã nạp lại” hoặc “đã kiểm thử phân quyền SAP”.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho tám bài thực hành</summary>

### Bài 1

r01/r04 khác source; r01/r05 khác client. B0 có 12 full K; bỏ cả source/client làm r01/r04/r05 chung một nhóm nên còn 10 khóa. Các thành phần khác giữ như K7. Kết luận: khóa rút gọn đã bị phản chứng trong baseline nhiều namespace; một sample đơn client không bao phủ tình huống đó.

Không đổi “chưa thấy trùng” thành chứng minh tính duy nhất cho năm, client hoặc nguồn chưa xuất hiện. Trước khi harmonize namespace cần quy tắc danh tính có bằng chứng, không chỉ bỏ hai cột.

### Bài 2

Actual: VND ONLINE 0/STORE 115000; USD ONLINE 0/STORE 8000. Expected: VND ONLINE 100000/STORE 15000; USD ONLINE 10000/STORE −2000. Difference tương ứng −100000/+100000 VND và −10000/+10000 USD-cent. Tổng VND 115000/USD 8000 khớp nhưng 6 item thành 4 nhóm document, channel không đại diện. FAIL cho current-item và báo cáo kênh; không dùng tổng khớp làm lý do bỏ kiểm.

### Bài 3

Theo thứ tự gốc: VND 15000/USD −2000. Đảo thứ tự: VND 75000/USD 10000. Cả hai đều không phải chuẩn VND 115000/USD 8000. Có thể kết luận mô hình lab thiếu item phụ thuộc thứ tự và mất danh tính. Không thể kết luận request SAP thật sẽ chọn đúng một trong hai kết quả này; cần đúng metadata, mode và bằng chứng xử lý thật.

### Bài 4

B0=(12;235000;8000), e1=(12;255000;8000), e2=(12;235000;8000), e3=(11;260000;8000), e4=(12;270000;8000), theo thứ tự count/VND/USD-cent. So B0, r01/r02 thay payload, r09 vắng, r13 mới; r08 zero còn.

Xóa −25000 loại một đóng góp âm nên tổng tăng 25000. Nếu dùng AFTER 0 hợp lệ thay e3 theo hợp đồng riêng, r09 vẫn hiện hữu và kết thúc sau e4 có 13 K, tổng tiền giống 270000/8000. Vì thế SUM không phân biệt delete và zero.

### Bài 5

- Bù trừ: missing=0/extra=0/changed=2/duplicates=0; count và tổng currency giữ nguyên, FAIL payload.
- Bỏ zero: missing=1/extra=0/changed=0/duplicates=0; tổng tiền giữ nguyên nhưng count giảm, FAIL đầy đủ.
- Đổi document của zero: missing=1/extra=1/changed=0/duplicates=0; cả count và tổng giữ nguyên, FAIL danh tính.

“changed” ở đây chỉ so payload trên giao của hai tập K. Đổi K tạo missing+extra, không tự gán thành một changed. Muốn nhận diện đổi danh tính cần bằng chứng quan hệ riêng, không ghép hai dòng chỉ vì amount đều 0.

### Bài 6

A sai với current item: r01 nhận hai request có hai K và tổng 220000 thay hiện trạng 120000. B có thể là một sản phẩm tổng hợp khác nếu hợp đồng grain, cập nhật và truy vết được xác nhận; không được gọi nó là full item hoặc dùng channel cuối. C là hướng đề xuất hợp lý nhưng chưa triển khai; cần xác nhận mapping, khả năng phục hồi từ nguồn đủ và tiêu chí hậu kiểm. Không phương án nào tự cho phép thay đổi hệ thống.

### Bài 7

Chưa đủ kết luận K aDSO thiếu vì điểm trước join đã khớp full K/payload. Giữ multiplicity từng K sau join, các khóa/phạm vi phía tham chiếu, điều kiện ngôn ngữ/hiệu lực và mapping chiều nhóm. Kiểm xem join 1:n, lọc hoặc thuộc tính nhóm có làm nhân fact hay thêm ô. Thêm language vào K fact có thể tạo grain fact×language, không sửa một join sai trong mô hình báo cáo. Query 5 ô cũng cần so đúng filter/group, không tự so với 12 dòng chi tiết.

### Bài 8

Một hồ sơ đủ ranh giới có thể viết:

```text
Case IMPACT-K7-v1, chỉ dữ liệu tổng hợp trong bộ nhớ.
Grain chuẩn: current item theo source/client/company/year/doc/item/ledger.
B0 FULL có 12 K; C=A/100/1000/2026/0L có 6 item.
K ứng viên thiếu item; hai collision r01/r02 và r10/r11.
Overwrite cuối mảng còn 4 dòng, VND 15000/USD -2000 cent.
SUM theo document/currency còn 4 nhóm, VND 115000/USD 8000 khớp.
Nhưng VND ONLINE 0/STORE 115000; USD ONLINE 0/STORE 8000 sai.
Chuẩn C: VND ONLINE 100000/STORE 15000; USD ONLINE 10000/STORE -2000.
B1 chuẩn sau e1-e4 có 12 K, VND 270000/USD 8000 cent.
Oracle 73 checks PASS; full-row diff và các phản chứng được kiểm.
FAIL ứng viên current-item và báo cáo theo channel của mô hình sai.
Chưa xác minh provider/release/mapping/metadata/quyền/runtime SAP.
Đề xuất kiểm thiết kế K7 và phạm vi dữ liệu; không có thao tác hệ thống.
```

Các dòng “oracle PASS” và “ứng viên FAIL” không mâu thuẫn: oracle PASS nghĩa là phép kiểm đã phát hiện đúng ứng viên sai, không phải ứng viên sai trở thành đúng.

</details>

## Câu hỏi tự kiểm tra

1. Nếu profile không thấy collision trong một sample đơn client, đã đủ chứng minh K đúng cho mọi nguồn chưa? Vì sao?
2. Vì sao một K có amount bằng zero vẫn cần được kiểm tính hiện hữu?
3. Hai lỗi ở hai item bù tiền cho nhau có thể vượt qua những chỉ số nào, và phép so nào vẫn phát hiện?
4. Currency được giữ riêng trong mô hình SUM thiếu item đã sửa được lỗi channel chưa?
5. Nhận một request mới có phải bằng chứng phát sinh thêm một business event hay current item không?
6. Khi nào số dòng giảm là một aggregate hợp lệ, không phải mất item ngoài ý muốn?
7. Vì sao không thể lấy oracle PASS làm xác nhận thiết kế khóa hoặc quyền sửa SAP thật?

<details>
<summary>Mở đáp án và giải thích cho bảy câu tự kiểm tra</summary>

1. Chưa. Sample có thể không chứa cùng mã ở client, source, năm hoặc ledger khác; cần định nghĩa grain và quy tắc danh tính nguồn cùng bằng chứng bao phủ, không chỉ quan sát không trùng.
2. Zero không đóng góp SUM nhưng vẫn mang danh tính, trạng thái và nguồn gốc. Bỏ r08 làm thiếu K dù tiền không đổi; nghiệp vụ đếm item hoặc truy vết sẽ trả lời sai.
3. Count, tập K và tổng currency có thể cùng khớp; nếu bù trong một nhóm thì cả SUM nhóm đó cũng khớp. So payload trên từng full K với expected độc lập vẫn thấy hai changed.
4. Chưa. Tách currency tránh cộng chéo đơn vị nhưng không làm một channel cuối đại diện cho nhiều item khác channel. Cần grain phù hợp/bridge, không chỉ thêm currency vào phép SUM.
5. Không. Request đo một lần vận chuyển; có thể chứa replay của cùng E hoặc ảnh mới của K cũ. Phải kiểm danh tính E/payload/version và K theo hợp đồng trước khi đếm.
6. Khi grain tổng hợp, số đo, chiều được giữ/bỏ, cập nhật và truy vết đã được chốt theo câu hỏi sản phẩm. Không được vẫn hứa current item hoặc gán channel cuối cho nhóm nhiều channel.
7. Oracle kiểm đúng fixture và thuật toán lab với các giả định đã kê. Nó không đọc metadata/provider/release, chứng minh nguồn đủ, runtime hay chấp thuận thao tác thật; những lớp đó phải có bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Grain current item hoặc aggregate được viết rõ; hồ sơ không đổi câu hỏi khi thấy tổng tiền khớp.
- [ ] K7 và namespace được giải thích bằng cặp collision; mã giữ primitive string và số không đầu.
- [ ] B0 FULL 12 K/VND235000/USD8000 cent được tách khỏi C/B0 sáu item và FULL/B1.
- [ ] Profile bỏ từng thành phần đạt 11/11/11/11/7/10/11; không nhận sample không trùng là chứng minh toàn nguồn.
- [ ] Hai mô hình overwrite/SUM thiếu item được tính riêng; không coi “dòng cuối” trong lab là kết quả SAP thật.
- [ ] Ứng viên SUM giữ VND115000/USD8000 trên C nhưng sai đủ bốn ô channel và giảm grain sáu item thành bốn nhóm.
- [ ] B1 có 12 K/VND270000/USD8000 cent, r01/r02 đúng payload mới, r09 vắng, r13 mới, r08 zero còn.
- [ ] Full-row diff với expected B1 độc lập có missing/extra/changed/duplicates đều zero khi đúng và bắt đủ offset/mất zero/thay K/duplicate zero.
- [ ] AFTER/DELETE, version, E và request có vai trò riêng; bốn replay không đổi fingerprint, xung đột cùng E bị từ chối.
- [ ] Biên mapping/persistence/join/Query được kiểm riêng; nhân dòng sau join không tự thành kết luận K aDSO thiếu.
- [ ] Phạm vi, filter/cut, quyền người xem và bằng chứng đầy đủ được xác nhận trước đối chiếu; thiếu bằng chứng thì HOLD, không tự mở quyền hoặc tái dựng bằng ước đoán.
- [ ] Kết luận tách PASS logic/FAIL ứng viên khỏi SAP chưa xác minh; đề xuất không bị ghi thành đã sửa metadata, nạp lại, activation hoặc kiểm quyền thật.

## 13. Kết luận và điều kiện bàn giao

Đánh giá tác động của khóa thiếu là chứng minh một phép nhập danh tính đã làm thay đổi câu hỏi báo cáo thế nào. Trong fixture, thiếu item có thể vừa làm mất tiền dưới overwrite, vừa giữ tổng nhưng làm sai channel dưới SUM. Các lỗi bù trừ, thiếu zero hoặc đổi K giữ nguyên count cho thấy không thể chỉ dựa vào một vài số tổng.

Hồ sơ bàn giao cần gắn grain với K, từng cặp collision, scope/cut, full-row expected và nhóm báo cáo. Nếu mô hình là aggregate có chủ ý, phải nói rõ thông tin nào đã bỏ và không được hứa truy vết item từ riêng aggregate. Nếu là current item, thêm request/amount/channel vào K để tránh trùng sẽ đổi grain và cần bị phản bác.

Kết quả ở đây chỉ xác nhận logic của dữ liệu tổng hợp. Chưa có kết nối, tải, activation, đo hiệu năng, kiểm quyền hoặc sửa aDSO thật. Một kết luận triển khai cần bằng chứng đúng provider/release và quy trình thay đổi được phép, không lấy PASS trong bộ nhớ thay cho các lớp bằng chứng đó.

## Tài liệu tham khảo

Các nguồn dưới đây giải thích cơ chế SAP; fixture K7, ID, tiền, mode AFTER/DELETE và oracle là thiết kế riêng của bài. Trang Learning có thể được cập nhật; cần đối chiếu landscape/release trước áp dụng. Link Help 2021 được ghi rõ như tài liệu phiên bản, không mặc định giao diện hay quy trình giống release khác.

1. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key, data fields và cách cập nhật key figure.
2. [Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ví dụ nhận ảnh mới cùng khóa và ranh giới activation/change log.
3. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): dạng ảnh, MOVE/SUM và ý nghĩa thứ tự.
4. [Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): modeling properties, semantic so với technical keys và ranh giới truy cập dữ liệu.
5. [Adding Fields — BW/4HANA 2.0 Modeling User Guide, 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cd94393d226c4ecf914fe61a6ab0edc1.html?version=2021.00): định nghĩa trường/InfoObject và khóa; trang được xác minh qua mục lục/trích đoạn lập chỉ mục.
6. [Standard DataStore Object — Help Portal](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): điều kiện Unique Data Records; đối chiếu phiên bản trước khi dùng.

