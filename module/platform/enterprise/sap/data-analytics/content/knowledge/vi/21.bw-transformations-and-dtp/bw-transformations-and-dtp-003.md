# Kiểm tra chuyển mã, đơn vị và giá trị mặc định

> **Trọng tâm bài học:** Kiểm chứng giá trị sau chuyển mã, đổi tiền và đổi đơn vị bằng danh tính, ngữ cảnh tham chiếu, precision và chính sách thiếu dữ liệu đã công bố. **Nguyên tắc cốt lõi:** Giữ raw và expected từng khóa độc lập; tổng tiền đúng không thay thế bằng chứng đúng code, lượng, trạng thái UNKNOWN/default và điểm làm tròn.

## Mục tiêu học tập

- Phân biệt chuyển biểu diễn mã với gộp danh tính, và chứng minh vai trò namespace bằng R01/R08.
- Phân loại NULL, blank, mã zero, số zero và giá trị nhỏ làm tròn về zero theo đúng hợp đồng.
- Tính EUR-cent và base-milli bằng scale nguồn, tỷ giá/hệ số đúng material, ngày và đơn vị.
- Giải thích chênh lệch giữa làm tròn từng dòng và sau tổng hợp mà không tự đặt dung sai.
- Đối chiếu từng K, payload, trace và các bucket để phát hiện lỗi bị tổng khớp che khuất.
- Bàn giao kết luận giới hạn trong fixture, tách khỏi dữ liệu đầy đủ, quyền, metadata và runtime SAP chưa xác minh.

## 1. Quy tắc chạy được chưa có nghĩa là giá trị đã đúng

Một Transformation có thể chuyển mọi dòng sang đích mà không báo lỗi kỹ thuật, nhưng báo cáo vẫn sai: mã khách hàng bị mất số không đầu, hai vật tư có cùng đơn vị BOX bị nhân cùng một hệ số, hoặc số tiền chưa biết bị thay bằng 0. Đặc biệt, một tổng doanh thu khớp không chứng minh các lượng bán và nhóm khách hàng còn đúng.

Bài này thuộc chương **Biến đổi và DTP** của module **SAP Data Analytics**. Trọng tâm là kiểm chứng các quy tắc chuyển đổi trước khi chấp nhận số liệu đi từ chứng từ nguồn qua BW/4HANA đến lớp báo cáo. Bài không dạy lại cách nối các trường; nó đặt câu hỏi khó hơn: giá trị sau mapping có còn đúng danh tính, đơn vị, thời điểm và ý nghĩa thiếu dữ liệu hay không?

**Phạm vi thực hành:** toàn bộ dữ liệu, mã nguồn, bảng tham chiếu, tỷ giá, hệ số và ngày trong fixture là tổng hợp. Mã JavaScript chỉ tính trên object trong bộ nhớ, không truy cập SAP, SQL, mạng, filesystem hay tài khoản. Không tạo hoặc chạy Transformation/DTP, không nạp tỷ giá, không sửa master data, không activation, đổi quyền hoặc phát hành đối tượng. Các ID bắt đầu LAB là nhãn bài tập, không phải tên kỹ thuật hoặc thông báo lỗi của SAP.

Kết quả cần có là một hồ sơ kiểm tra giá trị: đầu vào nguyên gốc, quy tắc có phiên bản, expected từng khóa, các ca phản chứng, phép đối soát số tiền và số lượng, cùng danh sách điều chưa xác minh trên hệ SAP thật. PASS trong bài chỉ xác nhận hợp đồng và hàm tính tổng hợp đã kiểm, không xác nhận runtime, cấu hình, quyền hoặc tính đầy đủ nguồn thực tế.

## 2. Phân biệt ba lớp chuyển đổi

### 2.1. Biểu diễn mã không phải thay đổi danh tính nghiệp vụ

Một mã bên ngoài `123` có thể cần biểu diễn nội bộ độ dài sáu là `000123` theo hợp đồng một miền cụ thể. Nhưng không được áp phép đó cho mọi chuỗi có chữ số. `A-01`, `a-01`, `01` và `1` có thể là bốn mã khác nhau. Việc chuyển mã chỉ đúng nếu đã biết miền, độ dài, quy tắc và nơi đầu vào đang ở dạng external hay internal.

Tài liệu SAP lịch sử phân biệt conversion routine liên quan DataSource và routine dùng trong BW, cho thấy vị trí xử lý cũng là một phần phải kiểm chứng. Không lấy cách hiển thị trên màn hình làm chứng cứ rằng giá trị lưu hoặc giá trị chuyển đã được chuẩn hóa đúng; không dùng tài liệu lịch sử để xác nhận tính năng trên một release BW/4HANA chưa kiểm. [SAP Help: Conversion Routines in the BW System, tài liệu lịch sử](https://help.sap.com/saphelp_ewm900/helpdata/en/4a/116c7866fb1b40e10000000a42189c/content.htm?no_cache=true)

Trong hồ sơ thực tế, cần ghi tối thiểu:

| Thành phần | Câu hỏi phải trả lời | Sai lầm cần chặn |
|---|---|---|
| Miền nguồn | Mã thuộc hệ, client và đối tượng nào? | Coi hai nguồn cùng chuỗi là cùng đối tượng |
| Biểu diễn nguồn | External, internal, text hiển thị hay mã nghiệp vụ khác? | Chuyển hai lần vì tưởng chưa chuyển |
| Miền đích | Kiểu, độ dài, case và ký tự được phép là gì? | Trim, uppercase hoặc cắt chuỗi không có hợp đồng |
| Tính một-một | Hai mã nào được phép quy về một mã? | Gộp hai đối tượng chỉ vì bỏ số không đầu |
| Tham chiếu | Mapping/version/effective date nào áp dụng? | Dùng bảng mới nhất để diễn giải lại chứng từ cũ |
| Ngoại lệ | Thiếu, không hợp lệ, không tìm thấy và nhiều kết quả xử lý ra sao? | Tất cả cùng rơi vào mã mặc định |

Đệm số không trong fixture bên dưới là **quy tắc riêng của LAB-CODE-01**, không phải bản triển khai hoặc chứng nhận của ALPHA. Bài không gọi conversion exit và không khẳng định routine nào được hỗ trợ trong mọi tổ hợp release/runtime.

### 2.2. Chuyển giá trị theo đơn vị không phải đổi nhãn

`2 BOX` của M-A có thể là `24 EA`, còn `2 BOX` của M-B chỉ là `12 EA`. Gán cùng nhãn EA cho cả hai mà giữ nguyên số 2 là đổi nghĩa dữ liệu. Ngược lại, nhân đúng số nhưng vẫn giữ nhãn BOX cũng sai.

SAP Learning nêu rằng key figure loại Amount cần currency và loại Quantity cần unit; tham chiếu có thể cố định hoặc biến đổi theo bản ghi. Bởi vậy, kiểm một key figure cần đi cùng thông tin đo của nó, không chỉ kiểm cột số. [SAP Learning: Defining Key Figures](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/defining-key-figures_ebc89e0b-cf6e-4f2d-b871-46b3d335fca2)

Hồ sơ cần phân biệt:

- Chuyển giữa hai đơn vị cùng chiều đo, ví dụ G và KG.
- Chuyển phụ thuộc vật tư, ví dụ BOX và EA theo quy cách đóng gói.
- Chuyển tiền tệ theo cặp tiền, loại tỷ giá và ngày tham chiếu.
- Chỉ đổi cách trình bày số thập phân, không chuyển giá trị lưu.

Ba lớp này không thay thế nhau. Không suy từ việc hai trường đều có kiểu số rằng có thể cộng, chia hoặc dùng chung một hệ số.

### 2.3. Giá trị mặc định không phải bằng chứng quan sát được

`NULL`, chuỗi rỗng, mã `0` và số tiền bằng 0 là bốn loại dữ kiện khác nhau. Thay tất cả bằng `0` giúp cột trông đầy nhưng phá hủy khả năng phân biệt “không biết” với “đã biết bằng không”. Một giá trị mặc định hợp lệ cũng cần lý do và dấu vết cho biết nó không đến trực tiếp từ chứng từ.

Tài liệu Transformation Rules phân biệt Direct Assignment, Constant, Initial và các lookup; với lookup aDSO, hành vi không tìm thấy có thể dẫn tới lỗi hoặc giá trị hằng tùy lựa chọn. Đây là các cơ chế khác nhau, không phải quyết định nghiệp vụ mặc định giống nhau. [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

Trong fixture, channel NULL được đưa vào nhóm UNASSIGNED và giữ trạng thái DEFAULT_MISSING. Đây là một quyết định lab được công bố, không phải khẳng định SAP mặc định làm như vậy. Currency hoặc amount thiếu không được tự lấp; chúng bị từ chối vì chưa đủ thông tin đo tiền.

## 3. Hợp đồng kiểm tra phải đi trước lựa chọn chức năng

### 3.1. Một rule card có thể kiểm lại

Mỗi quy tắc nên có đầu vào, kết quả, miền và cách xử lý ngoại lệ. Một nhãn như “chuẩn hóa khách hàng” không đủ cho người khác viết expected độc lập.

| Rule | Hợp đồng LAB-VALUE-v1 | Điều không được ngầm làm |
|---|---|---|
| V01 | K gồm source/client/company/year/document/item; mọi phần là primitive string đúng miền | Đưa customer hoặc channel vào K để né xung đột |
| V02 | Customer NULL giữ NULL với UNKNOWN; chuỗi 1–6 chữ số đệm trái tới sáu; `0` hợp lệ | Đổi NULL thành `000000`, ép số hoặc cắt mã quá dài |
| V03 | Channel xét cả source; chỉ NULL dùng UNASSIGNED/DEFAULT_MISSING | Xem blank là NULL hoặc dùng mapping S4A cho S4B |
| V04 | Amount là chuỗi thập phân chuẩn, có dấu, không vượt scale của currency nguồn | Chia mọi tiền cho 100 hoặc dùng amount thiếu như zero |
| V05 | Tỷ giá đúng ngày/cặp/loại LAB; đích EUR-cent; làm tròn từng dòng | Lấy tỷ giá gần nhất hoặc tỷ giá hôm nay khi thiếu |
| V06 | Quantity là chuỗi có tối đa ba chữ số lẻ; factor theo material/unit/day | Nhân mọi BOX với 12 hoặc chỉ thay unit |
| V07 | Giữ source amount/unit/value và ID tham chiếu bên cạnh giá trị đổi | Xóa nguồn vì đích đã trông đẹp |
| V08 | Batch giữ nguyên raw, mỗi ID và mỗi K xuất hiện tối đa một lần | Tự dedup/overwrite giữa hai dòng cùng K |
| V09 | Schema, miền, precision hoặc tham chiếu không đủ thì reject có mã riêng | Dùng một catch-all rồi xuất 0 cho đủ dòng |

Độ dài và giới hạn số trong bảng là lựa chọn bài tập, không phải giới hạn của một field BW vật lý. Khi hiện thực, cần đối chiếu InfoObject/field thực, kiểu dữ liệu, scale, tham chiếu, metadata và runtime được hỗ trợ. Không lấy JavaScript BigInt làm kiểu dữ liệu SAP.

### 3.2. Tách biên dữ liệu khỏi biên vận chuyển

Transformation mô tả logic chuyển giá trị; DTP chuyển dữ liệu theo luồng đã thiết kế. Một kết quả “đã xử lý” không thay câu hỏi về rule hoặc expected. Để định vị lỗi, đối chiếu giá trị tại từng biên theo cùng K và cùng bản tham chiếu:

1. Chuỗi raw mà bài tập nhận.
2. K, code và trạng thái thiếu sau kiểm miền.
3. Số nguyên theo scale nguồn, chưa chuyển đơn vị.
4. Tử/mẫu cùng ID hệ số hoặc tỷ giá được chọn.
5. Giá trị đích đã làm tròn và tham chiếu đích.
6. Nhóm báo cáo dự kiến, không chỉ tổng toàn tập.

Không cần mở hệ thống thật để chứng minh một rule card còn mâu thuẫn. Chẳng hạn, cùng hợp đồng vừa yêu cầu giữ NULL vừa yêu cầu mọi customer luôn có sáu chữ số là mâu thuẫn phải giải quyết trước khi triển khai.

### 3.3. Luồng kiểm chứng giá trị và nhánh dừng

```mermaid
flowchart TD
  A["Raw VALUE-03 và hợp đồng LAB-VALUE-v1"] --> B["Kiểm schema, K và miền code"]
  B --> C{"NULL được chính sách cho phép?"}
  C -->|Có| D["Giữ UNKNOWN hoặc DEFAULT_MISSING có dấu vết"]
  C -->|Không thiếu| E["Giữ giá trị OBSERVED và scale nguồn"]
  B -->|Sai miền hoặc kiểu| X["Rejection manifest theo ID và lỗi đầu tiên"]
  C -->|Thiếu bắt buộc| X
  D --> F["Chọn duy nhất rate và factor đúng ngày, material, unit"]
  E --> F
  F -->|Thiếu hoặc nhiều tham chiếu| X
  F --> G["Tính phân số và làm tròn từng dòng"]
  G --> H["Giữ raw, cặp nguồn-đích và trace"]
  H --> I["So K, payload, trace với expected độc lập"]
  I --> J["So currency, material-unit và channel buckets"]
  J --> K["Kết luận PASS logic fixture, không xác nhận SAP"]
```

Nhánh reject không sinh dòng zero để giữ đủ count. Artifact cuối vẫn giữ raw của cả accepted lẫn rejected; đường PASS chỉ nói các giá trị trong phạm vi lab đã được kiểm, còn mười dòng lỗi của nguồn không tự biến thành dữ liệu báo cáo được nghiệm thu.

## 4. Mã hợp lệ, mã không biết và giá trị rỗng

### 4.1. Kiểu dữ liệu là một phần của quy tắc

Mã chứng từ `8101` và item `001` phải đi qua dưới dạng chuỗi. Nếu item bị ép thành số 1, phép chuyển ngược không chứng minh được có phải nguồn ban đầu là `001`, `01` hay `1`. Một mã vẫn đọc được không có nghĩa là đường truy vết còn nguyên.

Đối với customer của lab:

- `123` và `000123` cùng chuẩn hóa thành `000123` vì hợp đồng miền đã cho phép.
- `0` trở thành `000000` và mang OBSERVED. Không phải UNKNOWN.
- NULL giữ giá trị NULL và UNKNOWN; không sinh customer giả.
- Chuỗi rỗng, khoảng trắng, `12A`, số 123 hoặc chuỗi dài bảy chữ số bị từ chối.

Hai dòng cùng customer không vì thế thành một giao dịch. Customer là thuộc tính phân tích ở đây; K vẫn là danh tính dòng chứng từ. Không dùng bảng customer đã gộp để thay expected của tập giao dịch.

### 4.2. Cùng source code có thể khác nghĩa theo namespace

LAB-CHANNEL-01 có đúng ba ánh xạ:

| source | channel nguồn | channel đích | Trạng thái |
|---|---|---|---|
| S4A | 01 | ONLINE | OBSERVED |
| S4A | 02 | STORE | OBSERVED |
| S4B | 01 | PARTNER | OBSERVED |
| S4A hoặc S4B | NULL | UNASSIGNED | DEFAULT_MISSING |

S4B/02 không được suy ra là STORE. Một mapping thiếu không giống raw NULL: NULL có chính sách mặc định đã công bố; mã 02 ở S4B chưa được định nghĩa và phải báo CHANNEL_CODE. Chuỗi rỗng cũng không được tự xem là NULL.

Trong báo cáo, tổng tiền không đổi nếu chuyển S4B/01 từ PARTNER sang ONLINE sai. Nhưng các ô channel thay đổi. Vì vậy, phải kiểm source trong khóa lookup, payload từng K và kết quả phân bổ theo channel.

### 4.3. Theo dõi mức dùng mặc định

Một nhóm UNASSIGNED hữu ích khi không che nguyên nhân. Hồ sơ nên đếm số dòng default, số dòng unknown, số dòng rejected và số dòng quan sát thật bằng zero riêng. Không dùng một chỉ số “tỷ lệ trường không rỗng” để nói dữ liệu đã đầy đủ.

Nếu nguồn có thêm một giá trị mới, không tự đưa nó vào default chỉ vì chưa có mapping. Cần quyết định miền và phiên bản tham chiếu được phép. Bài này chỉ phát hiện và ghi kết quả, không thay bảng ánh xạ hoặc liên hệ người sở hữu dữ liệu.

## 5. Đơn vị, tỷ giá và thời điểm áp dụng

### 5.1. Giữ cặp nguồn và cặp đích

Một bản ghi chuyển tiền nên giữ ít nhất currency nguồn, amount nguồn, currency đích, amount đích và tham chiếu chuyển đổi. Với quantity, giữ material, source unit, source quantity, base unit và base quantity. Nếu cần tái hiện cách tính, thêm ID reference, ngày và cách làm tròn.

SAP Learning phân biệt chuyển đổi khi báo cáo với chuyển đổi trong Transformation; nếu lưu giá trị đã đổi, tài liệu khuyến nghị giữ giá trị gốc cạnh giá trị đã đổi để tránh mất thông tin. Bài áp dụng ý tưởng đó ở mức artifact logic, không chỉ định cấu trúc aDSO thực. [SAP Learning: Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb)

Không công nhận một phép chuyển chỉ vì source và target cùng hiển thị “2 chữ số lẻ”. Hai currency có thể có scale nguồn khác nhau. Trong fixture, JPY dùng scale 0, USD/EUR scale 2 và KWD scale 3. Đây là quy ước dữ liệu tổng hợp được công bố; không xác nhận cách external/internal scaling của field SAP nào.

### 5.2. Bảng tỷ giá tổng hợp có chủ đích

Loại tỷ giá **LAB** chỉ có nghĩa trong bài. Tỷ giá biểu diễn số đơn vị EUR cho một đơn vị major của currency nguồn. Không có inversion, triangulation hoặc fallback; thiếu đúng ngày là FX_RATE.

| fxId | day | source currency | target currency | Tử | Mẫu |
|---|---|---|---|---:|---:|
| FX16_USD | 20261216 | USD | EUR | 3 | 2 |
| FX17_USD | 20261217 | USD | EUR | 7 | 5 |
| FX16_JPY | 20261216 | JPY | EUR | 1 | 100 |
| FX17_JPY | 20261217 | JPY | EUR | 1 | 100 |
| FX16_KWD | 20261216 | KWD | EUR | 3 | 1 |
| FX17_KWD | 20261217 | KWD | EUR | 3 | 1 |
| FX16_EUR | 20261216 | EUR | EUR | 1 | 1 |
| FX17_EUR | 20261217 | EUR | EUR | 1 | 1 |

Cùng USD 1.01 có kết quả 152 EUR-cent ngày 16 và 141 EUR-cent ngày 17, theo quy tắc làm tròn của lab. Không phải cứ hai chứng từ cùng currency và amount là kết quả đổi phải giống nhau.

Tài liệu SAP lịch sử về currency translation trong Transformation mô tả việc chuyển từ currency nguồn sang currency đích và lựa chọn translation type; SAP Learning về mô hình chuyển đổi ở trên hỗ trợ khái niệm trong BW/4HANA. Hồ sơ hiện thực phải kiểm đúng loại và đầu vào được hỗ trợ; không được coi bảng LAB là tỷ giá SAP hay chỉ dẫn nạp một bảng hệ thống. [SAP Help: Currency Translation During Transformation, tài liệu lịch sử](https://help.sap.com/saphelp_snc70/helpdata/en/4a/27af0d81661d10e10000000a42189b/content.htm?no_cache=true)

### 5.3. Hệ số vật tư và ngày hiệu lực

LAB-UNIT-v1 định nghĩa factor là số base unit cho một source unit. Đối với hai ngày hợp lệ, factor dưới đây là toàn bộ tham chiếu, không tra cứu hoặc suy từ đơn vị có tên giống nhau.

| factorId | material | unit nguồn | base unit | day áp dụng | Tử | Mẫu |
|---|---|---|---|---|---:|---:|
| UA16_BOX | M-A | BOX | EA | 20261216 | 12 | 1 |
| UA17_BOX | M-A | BOX | EA | 20261217 | 10 | 1 |
| UA_EA | M-A | EA | EA | cả hai ngày | 1 | 1 |
| UB_BOX | M-B | BOX | EA | cả hai ngày | 6 | 1 |
| UC_G | M-C | G | KG | cả hai ngày | 1 | 1000 |
| UC_KG | M-C | KG | KG | cả hai ngày | 1 | 1 |
| UD_BAG | M-D | BAG | EA | cả hai ngày | 1 | 3 |

M-D cố ý có factor lẻ để kiểm precision. Đây không phải khẳng định mọi đơn vị EA thực tế được phép phân số, mà là miền đo lab có độ chính xác ba chữ số lẻ. Một hệ thống quản lý sản phẩm nguyên chiếc có thể cần quy tắc khác và không được sao chép giả định này.

Không có M-C/BOX. Nhìn thấy BOX trong dòng khác không đủ để tự chọn factor 12 hoặc 6. Không có factor mới “gần đúng” khi thiếu reference. Ngược lại, M-A/BOX ngày 17 dùng 10, không dùng 12 của ngày 16.

## 6. Precision và làm tròn phải có một điểm chốt

### 6.1. Quy tắc số của LAB-VALUE-v1

Giá trị raw là chuỗi thập phân dấu chấm, không separator hàng nghìn, không exponent, không dấu cộng và không khoảng trắng. Amount cho phép tối đa số chữ số lẻ của currency nguồn; quantity tối đa ba chữ số lẻ. Chưa có quyết định cho input nhiều precision hơn thì reject, không làm tròn âm thầm ngay khi parse.

Tất cả phép nhân/chia trong oracle dùng BigInt và phân số dương ở mẫu. Chỉ làm tròn ở bước cuối của từng dòng sang EUR-cent hoặc base-milli. Quy tắc: **nearest, tie away from zero**. Ví dụ:

| Phép tính | Chính xác trước làm tròn | Kết quả lab |
|---|---:|---:|
| USD 1.01 × 3/2 → EUR-cent | 151.5 | 152 |
| USD −1.01 × 3/2 → EUR-cent | −151.5 | −152 |
| KWD 1.005 × 3 → EUR-cent | 301.5 | 302 |
| KWD −1.005 × 3 → EUR-cent | −301.5 | −302 |
| M-D 1 BAG → base-milli | 1000/3 | 333 |
| M-D −0.001 BAG → base-milli | −1/3 | 0 |

Đây là hợp đồng toán học của bài, không phải thông báo rằng mọi phép chuyển đổi SAP dùng cùng rounding mode. Khi đi tới hiện thực, phải xác minh precision trung gian, rounding mode, scale đích, giới hạn số và vị trí làm tròn trên release/runtime thực. Không nhập kết quả JavaScript vào SAP để “ép” hệ thống khớp oracle này.

### 6.2. Làm tròn từng dòng khác làm tròn sau cộng

R05 và R06 mỗi dòng 1 BAG của M-D được làm tròn thành 333 base-milli. Cộng hai kết quả cho 666. Nhưng cộng quantity chính xác 2 BAG trước rồi đổi, `2000/3` làm tròn thành 667. Chênh 1 milli là hệ quả điểm làm tròn, không tự động là mất một dòng.

Một mini-case độc lập: hai dòng USD 0.01 cùng tỷ giá 3/2, mỗi dòng làm tròn 2 EUR-cent thì tổng 4. Đổi tổng USD 0.02 một lần cho 3 EUR-cent. Không cộng mini-case này vào fixture 20 dòng. Nó chỉ chứng minh vì sao hồ sơ phải ghi điểm làm tròn.

R10 quantity raw −0.001 BAG được làm tròn thành 0 base-milli nhưng vẫn có dòng và raw âm khác 0. Nó không trở thành dòng thiếu quantity hoặc sự kiện xóa. Cần giữ trạng thái đã làm tròn và tử/mẫu để giải thích mức nhỏ bị mất ở precision đích.

### 6.3. Đừng lấy số thập phân hiển thị làm dữ liệu gốc

Một giao diện hiển thị 0.33 không chứng minh giá trị lưu đúng 0.330, cũng không chứng minh giá trị trước chuyển là 1 BAG. Mọi expected trong bài dùng integer của đơn vị đã nêu. Nếu chuyển qua CSV, spreadsheet hoặc JSON để xem, tránh để công cụ tự ép mã thành số hoặc tự làm tròn; đầu vào kiểm chính vẫn là các literal trong bài.

## 7. Fixture VALUE-03 và expected độc lập

### 7.1. Đầu vào

Mỗi dòng là một dòng chứng từ hiện hành, không phải delta event. Tất cả có `client="100"`, `company="1000"`, `year="2026"`. K gồm source và năm trường còn lại, nên R01 và R08 không va chạm dù cùng document/item. ID R01 chỉ là nhãn kiểm thử, không thay K.

Chuỗi số trong bảng là raw text. NULL là giá trị null thật. `ARRAY[USD]` ở R20 là array một phần tử, không phải chuỗi USD. Các cột còn lại đều là chuỗi, kể cả item có số không đầu.

| id | source | document | item | day | customer | channel | material | unit | qty | currency | amount |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R01 | S4A | 8101 | 001 | 20261216 | 123 | 01 | M-A | BOX | 2 | USD | 1.01 |
| R02 | S4A | 8101 | 002 | 20261216 | 000123 | 02 | M-B | BOX | 2 | USD | -1.01 |
| R03 | S4A | 8102 | 001 | 20261216 | NULL | NULL | M-C | G | 1250 | JPY | 101 |
| R04 | S4A | 8103 | 001 | 20261216 | 0 | 01 | M-A | EA | 0 | USD | 0 |
| R05 | S4A | 8104 | 001 | 20261216 | 7 | 01 | M-D | BAG | 1 | KWD | 1.005 |
| R06 | S4A | 8105 | 001 | 20261216 | 7 | 01 | M-D | BAG | 1 | KWD | -1.005 |
| R07 | S4A | 8106 | 001 | 20261216 | 8 | 02 | M-A | BOX | -0.5 | EUR | -2.00 |
| R08 | S4B | 8101 | 001 | 20261216 | 123 | 01 | M-C | KG | 1.255 | USD | 1.01 |
| R09 | S4A | 8107 | 001 | 20261217 | 9 | 01 | M-A | BOX | 2 | USD | 1.01 |
| R10 | S4A | 8108 | 001 | 20261216 | NULL | 02 | M-D | BAG | -0.001 | USD | 0.01 |
| R11 | S4A | 8201 | 001 | 20261216 | 123 | 01 | M-A | BOX | 2 | usd | 1.01 |
| R12 | S4A | 8202 | 001 | 20261216 | 12A | 01 | M-A | BOX | 2 | USD | 1.01 |
| R13 | S4A | 8203 | 001 | 20261216 | 123 | chuỗi rỗng | M-A | BOX | 2 | USD | 1.01 |
| R14 | S4A | 8204 | 001 | 20261216 | 123 | 01 | M-C | BOX | 2 | USD | 1.01 |
| R15 | S4A | 8205 | 001 | 20261216 | 123 | 01 | M-A | BOX | 2 | USD | NULL |
| R16 | S4A | 8206 | 001 | 20261216 | 123 | 01 | M-A | BOX | 1.0001 | USD | 1.01 |
| R17 | S4A | 8207 | 001 | 20261218 | 123 | 01 | M-A | BOX | 2 | USD | 1.01 |
| R18 | S4A | 8208 | 001 | 20261216 | 123 | 01 | M-A | BOX | 2 | JPY | 1.01 |
| R19 | S4A | 8209 | 001 | 20261216 | 123 | 01 | M-X | BOX | 2 | USD | 1.01 |
| R20 | S4A | 8210 | 001 | 20261216 | 123 | 01 | M-A | BOX | 2 | ARRAY[USD] | 1.01 |

### 7.2. Expected payload từng dòng được chấp nhận

K, day, material và currency nguồn giữ đúng raw; source minor dùng scale nguồn, quantity nguồn dùng milli của unit nguồn. Bảng này là expected đã tự tính, không sinh từ hàm map. Mọi dòng đích có currency EUR; không bỏ các dòng có tiền hoặc lượng bằng 0.

| id | customer đích | customerState | channel đích | channelState | sourceMinor | EUR-cent | sourceQtyMilli | base unit | baseQtyMilli | fxId | factorId |
|---|---|---|---|---|---:|---:|---:|---|---:|---|---|
| R01 | 000123 | OBSERVED | ONLINE | OBSERVED | 101 | 152 | 2000 | EA | 24000 | FX16_USD | UA16_BOX |
| R02 | 000123 | OBSERVED | STORE | OBSERVED | -101 | -152 | 2000 | EA | 12000 | FX16_USD | UB_BOX |
| R03 | NULL | UNKNOWN | UNASSIGNED | DEFAULT_MISSING | 101 | 101 | 1250000 | KG | 1250 | FX16_JPY | UC_G |
| R04 | 000000 | OBSERVED | ONLINE | OBSERVED | 0 | 0 | 0 | EA | 0 | FX16_USD | UA_EA |
| R05 | 000007 | OBSERVED | ONLINE | OBSERVED | 1005 | 302 | 1000 | EA | 333 | FX16_KWD | UD_BAG |
| R06 | 000007 | OBSERVED | ONLINE | OBSERVED | -1005 | -302 | 1000 | EA | 333 | FX16_KWD | UD_BAG |
| R07 | 000008 | OBSERVED | STORE | OBSERVED | -200 | -200 | -500 | EA | -6000 | FX16_EUR | UA16_BOX |
| R08 | 000123 | OBSERVED | PARTNER | OBSERVED | 101 | 152 | 1255 | KG | 1255 | FX16_USD | UC_KG |
| R09 | 000009 | OBSERVED | ONLINE | OBSERVED | 101 | 141 | 2000 | EA | 20000 | FX17_USD | UA17_BOX |
| R10 | NULL | UNKNOWN | STORE | OBSERVED | 1 | 2 | -1 | EA | 0 | FX16_USD | UD_BAG |

Ví dụ R05: `1005 × 3 × 100 / 1000 = 301.5` EUR-cent, thành 302. R03: source minor 101 với scale 0; `101 × 1 × 100 / (100 × 1)=101` EUR-cent. Không dùng cùng công thức chia 100 cố định cho mọi currency.

### 7.3. Rejection manifest

| id | Mã lỗi lab duy nhất | Lý do trực tiếp |
|---|---|---|
| R11 | CURRENCY | Sai case, không thuộc miền currency |
| R12 | CUSTOMER_CODE | Mã không thuần chữ số theo miền lab |
| R13 | CHANNEL_CODE | Blank không phải NULL được default |
| R14 | UNIT_FACTOR | Không có M-C/BOX ở ngày đã cho |
| R15 | AMOUNT_MISSING | Chưa biết amount, không được dùng 0 |
| R16 | QTY_DECIMAL | Quá ba chữ số lẻ |
| R17 | FX_RATE | Không có đúng ngày 18 trong reference |
| R18 | AMOUNT_DECIMAL | JPY của lab không nhận phần lẻ |
| R19 | MATERIAL | Material không có trong miền |
| R20 | CURRENCY | Array không phải primitive string |

Thứ tự kiểm trong oracle là một phần của hợp đồng lỗi đầu tiên; nó không cố gắng trả mọi lỗi cùng lúc. Khi thay nhiều trường để thử, phải biết cổng nào được chạy trước, không ép expected theo lỗi mình muốn thấy.

### 7.4. Các số kiểm soát không thay thế expected từng K

| Nhóm | Số dòng accepted | Tổng theo đơn vị đã nêu |
|---|---:|---:|
| USD nguồn | 6 | 203 USD-cent |
| JPY nguồn | 1 | 101 JPY |
| KWD nguồn | 2 | 0 KWD-milli |
| EUR nguồn | 1 | -200 EUR-cent |
| EUR đích | 10 | 196 EUR-cent |
| M-A/EA đích | 4 | 38000 milli |
| M-B/EA đích | 1 | 12000 milli |
| M-C/KG đích | 2 | 2505 milli |
| M-D/EA đích | 3 | 666 milli |

Không cộng 203, 101, 0 và −200 thành “104 tiền nguồn”. Chỉ tổng EUR đích có cùng đơn vị và chính sách đổi đã công bố. Quantity vẫn tách material/baseUnit; một tổng EA của mọi vật tư không tự là chỉ tiêu nghiệp vụ hữu ích.

Phân bổ EUR-cent: ONLINE 293, STORE −350, PARTNER 152, UNASSIGNED 101; tổng 196. Có hai customer UNKNOWN, một channel DEFAULT_MISSING và một customer OBSERVED có mã 000000. Các số đếm này kiểm ý nghĩa thiếu dữ liệu, không phải tỷ lệ chất lượng áp dụng mọi nguồn.

## 8. Oracle JavaScript chỉ chạy trong bộ nhớ

Mã tự chứa dưới đây có raw và expected riêng bằng literal. Nó kiểm raw không bị sửa, mỗi ID có kết quả đúng, K accepted duy nhất, từng trường payload cùng trace đúng, rồi mới kiểm tổng. Tất cả mã lỗi, rateId và factorId là của lab.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks=0;
const same=(a,b,label)=>{assert.deepEqual(a,b,label);checks++;};
const must=(v,label)=>{assert.ok(v,label);checks++;};
const clone=v=>structuredClone(v);
const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
const fail=c=>{throw new Error(c);};
const need=(v,c)=>{if(!v)fail(c);};
const LIMIT=999999999999n; // Lab bound only, not a SAP field limit.
const abs=n=>n<0n?-n:n;
const fields=["id","source","client","company","year","document","item",
  "day","customer","channel","material","unit","qty","currency","amount"];
const scales=Object.freeze({USD:2,JPY:0,KWD:3,EUR:2});
const channels=Object.freeze({S4A:Object.freeze({"01":"ONLINE","02":"STORE"}),
  S4B:Object.freeze({"01":"PARTNER"})});
const fxRows=[
  ["FX16_USD","20261216","USD","3","2"],
  ["FX17_USD","20261217","USD","7","5"],
  ["FX16_JPY","20261216","JPY","1","100"],
  ["FX17_JPY","20261217","JPY","1","100"],
  ["FX16_KWD","20261216","KWD","3","1"],
  ["FX17_KWD","20261217","KWD","3","1"],
  ["FX16_EUR","20261216","EUR","1","1"],
  ["FX17_EUR","20261217","EUR","1","1"]
];
const factorRows=[
  ["UA16_BOX","M-A","BOX","EA","20261216","20261216","12","1"],
  ["UA17_BOX","M-A","BOX","EA","20261217","20261217","10","1"],
  ["UA_EA","M-A","EA","EA","20261216","20261217","1","1"],
  ["UB_BOX","M-B","BOX","EA","20261216","20261217","6","1"],
  ["UC_G","M-C","G","KG","20261216","20261217","1","1000"],
  ["UC_KG","M-C","KG","KG","20261216","20261217","1","1"],
  ["UD_BAG","M-D","BAG","EA","20261216","20261217","1","3"]
];
// Canonical decimal text to integer at the declared scale, no Number coercion.
function scaled(v,scale,prefix){
  if(v===null)fail(prefix+"_MISSING");
  need(typeof v==="string",prefix+"_TYPE");
  const re=scale===0?/^-?(0|[1-9][0-9]*)$/:
    new RegExp("^-?(0|[1-9][0-9]*)(\\.[0-9]{1,"+scale+"})?$");
  need(re.test(v),prefix+"_DECIMAL");
  const negative=v.startsWith("-");
  const [a,b=""]=(negative?v.slice(1):v).split(".");
  const n=BigInt(a+b.padEnd(scale,"0"))*(negative?-1n:1n);
  need(abs(n)<=LIMIT,prefix+"_RANGE");
  return n;
}
function rounded(num,den){
  need(den>0n,"DENOMINATOR");
  const q=abs(num)/den,rem=abs(num)%den;
  return (num<0n?-1n:1n)*(q+(2n*rem>=den?1n:0n));
}
function exactlyOne(rows,code){need(rows.length===1,code);return rows[0];}
function keyOf(r){return [r.source,r.client,r.company,r.year,r.document,r.item];}
function mapRow(r,fx=fxRows,factors=factorRows){
  need(r!==null&&typeof r==="object"&&!Array.isArray(r)&&
    Object.keys(r).length===fields.length&&fields.every(k=>own(r,k)),"SCHEMA");
  need(typeof r.id==="string"&&/^R[0-9]{2}$/.test(r.id),"ID");
  const key=keyOf(r);
  need(key.every(v=>typeof v==="string")&&["S4A","S4B"].includes(r.source)&&
    r.client==="100"&&r.company==="1000"&&r.year==="2026"&&
    /^[0-9]{4}$/.test(r.document)&&/^[0-9]{3}$/.test(r.item),"KEY");
  need(typeof r.day==="string"&&/^202612(16|17|18)$/.test(r.day),"DAY");
  let customer=null,customerState="UNKNOWN";
  if(r.customer!==null){
    need(typeof r.customer==="string"&&/^[0-9]{1,6}$/.test(r.customer),"CUSTOMER_CODE");
    customer=r.customer.padStart(6,"0");customerState="OBSERVED";
  }
  let channel="UNASSIGNED",channelState="DEFAULT_MISSING";
  if(r.channel!==null){
    need(typeof r.channel==="string"&&own(channels[r.source],r.channel),"CHANNEL_CODE");
    channel=channels[r.source][r.channel];channelState="OBSERVED";
  }
  need(typeof r.currency==="string"&&own(scales,r.currency),"CURRENCY");
  const sourceMinor=scaled(r.amount,scales[r.currency],"AMOUNT");
  const rate=exactlyOne(fx.filter(x=>x[1]===r.day&&x[2]===r.currency),"FX_RATE");
  const fxNum=sourceMinor*BigInt(rate[3])*100n;
  const fxDen=BigInt(rate[4])*10n**BigInt(scales[r.currency]);
  need(BigInt(rate[3])>0n&&BigInt(rate[4])>0n,"FX_FACTOR");
  const eurCent=rounded(fxNum,fxDen);
  need(abs(eurCent)<=LIMIT,"TARGET_AMOUNT_RANGE");
  need(typeof r.material==="string"&&["M-A","M-B","M-C","M-D"].includes(r.material),"MATERIAL");
  need(typeof r.unit==="string","UNIT_FACTOR");
  const qtySourceMilli=scaled(r.qty,3,"QTY");
  const factor=exactlyOne(factors.filter(x=>x[1]===r.material&&x[2]===r.unit&&
    x[4]<=r.day&&r.day<=x[5]),"UNIT_FACTOR");
  need(BigInt(factor[6])>0n&&BigInt(factor[7])>0n,"UNIT_FACTOR_VALUE");
  const qtyNum=qtySourceMilli*BigInt(factor[6]),qtyDen=BigInt(factor[7]);
  const qtyBaseMilli=rounded(qtyNum,qtyDen);
  need(abs(qtyBaseMilli)<=LIMIT,"TARGET_QTY_RANGE");
  return {
    key,day:r.day,customer,customerState,channel,channelState,
    material:r.material,sourceCurrency:r.currency,sourceMinor:sourceMinor.toString(),
    targetCurrency:"EUR",eurCent:eurCent.toString(),sourceUnit:r.unit,
    qtySourceMilli:qtySourceMilli.toString(),baseUnit:factor[3],
    qtyBaseMilli:qtyBaseMilli.toString(),fxId:rate[0],factorId:factor[0],
    trace:{fxNum:fxNum.toString(),fxDen:fxDen.toString(),
      fxRounded:fxNum%fxDen!==0n,qtyNum:qtyNum.toString(),qtyDen:qtyDen.toString(),
      qtyRounded:qtyNum%qtyDen!==0n,rule:"LAB-VALUE-v1",rateType:"LAB"}
  };
}
function run(rows){
  need(Array.isArray(rows)&&Object.keys(rows).length===rows.length,"BATCH_SCHEMA");
  const ids=new Set(),keys=new Set(),out=[];
  for(const row of rows){
    need(row!==null&&typeof row==="object"&&!Array.isArray(row),"SCHEMA");
    need(!ids.has(row.id),"DUPLICATE_ID");ids.add(row.id);
    const k=JSON.stringify(keyOf(row));
    need(!keys.has(k),"DUPLICATE_KEY");keys.add(k);
    try{out.push({id:row.id,raw:clone(row),payload:mapRow(row)});}
    catch(e){out.push({id:row.id,raw:clone(row),error:e.message});}
  }
  return out;
}
const rawTable=[
  ["R01","S4A","8101","001","20261216","123","01","M-A","BOX","2","USD","1.01"],
  ["R02","S4A","8101","002","20261216","000123","02","M-B","BOX","2","USD","-1.01"],
  ["R03","S4A","8102","001","20261216",null,null,"M-C","G","1250","JPY","101"],
  ["R04","S4A","8103","001","20261216","0","01","M-A","EA","0","USD","0"],
  ["R05","S4A","8104","001","20261216","7","01","M-D","BAG","1","KWD","1.005"],
  ["R06","S4A","8105","001","20261216","7","01","M-D","BAG","1","KWD","-1.005"],
  ["R07","S4A","8106","001","20261216","8","02","M-A","BOX","-0.5","EUR","-2.00"],
  ["R08","S4B","8101","001","20261216","123","01","M-C","KG","1.255","USD","1.01"],
  ["R09","S4A","8107","001","20261217","9","01","M-A","BOX","2","USD","1.01"],
  ["R10","S4A","8108","001","20261216",null,"02","M-D","BAG","-0.001","USD","0.01"],
  ["R11","S4A","8201","001","20261216","123","01","M-A","BOX","2","usd","1.01"],
  ["R12","S4A","8202","001","20261216","12A","01","M-A","BOX","2","USD","1.01"],
  ["R13","S4A","8203","001","20261216","123","","M-A","BOX","2","USD","1.01"],
  ["R14","S4A","8204","001","20261216","123","01","M-C","BOX","2","USD","1.01"],
  ["R15","S4A","8205","001","20261216","123","01","M-A","BOX","2","USD",null],
  ["R16","S4A","8206","001","20261216","123","01","M-A","BOX","1.0001","USD","1.01"],
  ["R17","S4A","8207","001","20261218","123","01","M-A","BOX","2","USD","1.01"],
  ["R18","S4A","8208","001","20261216","123","01","M-A","BOX","2","JPY","1.01"],
  ["R19","S4A","8209","001","20261216","123","01","M-X","BOX","2","USD","1.01"],
  ["R20","S4A","8210","001","20261216","123","01","M-A","BOX","2",["USD"],"1.01"]
];
const input=rawTable.map(([id,source,document,item,day,customer,channel,material,unit,qty,currency,amount])=>
  ({id,source,client:"100",company:"1000",year:"2026",document,item,day,
    customer,channel,material,unit,qty,currency,amount}));
const frozenInput=clone(input),frozenFx=clone(fxRows),frozenFactors=clone(factorRows);
// Independent expected literals, not mapRow output or a copy of candidate data.
// Columns: id,source,doc,item,day,customer,customerState,channel,channelState,
// material,srcCurrency,srcMinor,eurCent,srcUnit,srcQtyMilli,baseUnit,baseQtyMilli,fxId,factorId.
const expectedRows=[
  ["R01","S4A","8101","001","20261216","000123","OBSERVED","ONLINE","OBSERVED","M-A","USD","101","152","BOX","2000","EA","24000","FX16_USD","UA16_BOX"],
  ["R02","S4A","8101","002","20261216","000123","OBSERVED","STORE","OBSERVED","M-B","USD","-101","-152","BOX","2000","EA","12000","FX16_USD","UB_BOX"],
  ["R03","S4A","8102","001","20261216",null,"UNKNOWN","UNASSIGNED","DEFAULT_MISSING","M-C","JPY","101","101","G","1250000","KG","1250","FX16_JPY","UC_G"],
  ["R04","S4A","8103","001","20261216","000000","OBSERVED","ONLINE","OBSERVED","M-A","USD","0","0","EA","0","EA","0","FX16_USD","UA_EA"],
  ["R05","S4A","8104","001","20261216","000007","OBSERVED","ONLINE","OBSERVED","M-D","KWD","1005","302","BAG","1000","EA","333","FX16_KWD","UD_BAG"],
  ["R06","S4A","8105","001","20261216","000007","OBSERVED","ONLINE","OBSERVED","M-D","KWD","-1005","-302","BAG","1000","EA","333","FX16_KWD","UD_BAG"],
  ["R07","S4A","8106","001","20261216","000008","OBSERVED","STORE","OBSERVED","M-A","EUR","-200","-200","BOX","-500","EA","-6000","FX16_EUR","UA16_BOX"],
  ["R08","S4B","8101","001","20261216","000123","OBSERVED","PARTNER","OBSERVED","M-C","USD","101","152","KG","1255","KG","1255","FX16_USD","UC_KG"],
  ["R09","S4A","8107","001","20261217","000009","OBSERVED","ONLINE","OBSERVED","M-A","USD","101","141","BOX","2000","EA","20000","FX17_USD","UA17_BOX"],
  ["R10","S4A","8108","001","20261216",null,"UNKNOWN","STORE","OBSERVED","M-D","USD","1","2","BAG","-1","EA","0","FX16_USD","UD_BAG"]
];
const expected=expectedRows.map(([id,source,document,item,day,customer,customerState,
  channel,channelState,material,sourceCurrency,sourceMinor,eurCent,sourceUnit,
  qtySourceMilli,baseUnit,qtyBaseMilli,fxId,factorId])=>({id,payload:{
    key:[source,"100","1000","2026",document,item],day,customer,customerState,
    channel,channelState,material,sourceCurrency,sourceMinor,targetCurrency:"EUR",
    eurCent,sourceUnit,qtySourceMilli,baseUnit,qtyBaseMilli,fxId,factorId}}));
const expectedErrors=[
  ["R11","CURRENCY"],["R12","CUSTOMER_CODE"],["R13","CHANNEL_CODE"],
  ["R14","UNIT_FACTOR"],["R15","AMOUNT_MISSING"],["R16","QTY_DECIMAL"],
  ["R17","FX_RATE"],["R18","AMOUNT_DECIMAL"],["R19","MATERIAL"],["R20","CURRENCY"]
];
const expectedTrace=[
  ["R01","30300","200",true,"24000","1",false],
  ["R02","-30300","200",true,"12000","1",false],
  ["R03","10100","100",false,"1250000","1000",false],
  ["R04","0","200",false,"0","1",false],
  ["R05","301500","1000",true,"1000","3",true],
  ["R06","-301500","1000",true,"1000","3",true],
  ["R07","-20000","100",false,"-6000","1",false],
  ["R08","30300","200",true,"1255","1",false],
  ["R09","70700","500",true,"20000","1",false],
  ["R10","300","200",true,"-1","3",true]
].map(([id,fxNum,fxDen,fxRounded,qtyNum,qtyDen,qtyRounded])=>({id,
  trace:{fxNum,fxDen,fxRounded,qtyNum,qtyDen,qtyRounded,rule:"LAB-VALUE-v1",rateType:"LAB"}}));
const output=run(input),accepted=output.filter(r=>r.payload),rejected=output.filter(r=>r.error);
same([output.length,accepted.length,rejected.length],[20,10,10],"disposition counts");
same(input,frozenInput,"raw input unchanged");
for(const row of output)same(row.raw,input.find(x=>x.id===row.id),"raw preserved "+row.id);
same(rejected.map(r=>[r.id,r.error]),expectedErrors,"rejection manifest");
const withoutTrace=rows=>rows.map(({id,payload:{trace,...payload}})=>({id,payload}));
same(withoutTrace(accepted),expected,"all accepted key/payloads");
same(accepted.map(({id,payload})=>({id,trace:payload.trace})),expectedTrace,"independent trace manifest");
same(new Set(accepted.map(r=>JSON.stringify(r.payload.key))).size,10,"unique full keys");
function buckets(rows,key,value){
  const out={};
  for(const {payload:p} of rows){const k=key(p);out[k]??={count:0,sum:0n};
    out[k].count++;out[k].sum+=BigInt(value(p));}
  return Object.fromEntries(Object.entries(out).sort().map(([k,v])=>[k,[v.count,v.sum.toString()]]));
}
same(buckets(accepted,p=>p.sourceCurrency,p=>p.sourceMinor),
  {EUR:[1,"-200"],JPY:[1,"101"],KWD:[2,"0"],USD:[6,"203"]},"source money buckets");
same(buckets(accepted,p=>p.targetCurrency,p=>p.eurCent),{EUR:[10,"196"]},"target money");
same(buckets(accepted,p=>p.material+"/"+p.baseUnit,p=>p.qtyBaseMilli),
  {"M-A/EA":[4,"38000"],"M-B/EA":[1,"12000"],"M-C/KG":[2,"2505"],"M-D/EA":[3,"666"]},"quantity buckets");
same(buckets(accepted,p=>p.channel,p=>p.eurCent),
  {ONLINE:[5,"293"],PARTNER:[1,"152"],STORE:[3,"-350"],UNASSIGNED:[1,"101"]},"channel allocation");
same([accepted.filter(r=>r.payload.customerState==="UNKNOWN").length,
  accepted.filter(r=>r.payload.channelState==="DEFAULT_MISSING").length],[2,1],"missing states");
same(accepted.find(r=>r.id==="R04").payload.customer,"000000","observed zero customer");
// Negative probes are independent of the 20-row fixture; do not add their amounts.
function rejects(fn,code,label){let got="NO_ERROR";try{fn();}catch(e){got=e.message;}same(got,code,label);}
const probe=(patch,code)=>{const r={...clone(input[0]),...patch},before=clone(r);
  rejects(()=>mapRow(r),code,"probe "+code);same(r,before,"probe immutable "+code);};
probe({customer:123},"CUSTOMER_CODE");
probe({customer:"1234567"},"CUSTOMER_CODE");
probe({channel:" 01"},"CHANNEL_CODE");
probe({source:"S4B",channel:"02"},"CHANNEL_CODE");
probe({currency:new String("USD")},"CURRENCY");
probe({amount:1.01},"AMOUNT_TYPE");
probe({amount:"1,01"},"AMOUNT_DECIMAL");
probe({amount:"+1.01"},"AMOUNT_DECIMAL");
probe({amount:"1e2"},"AMOUNT_DECIMAL");
probe({amount:"1.001"},"AMOUNT_DECIMAL");
probe({qty:null},"QTY_MISSING");
probe({item:1},"KEY");
probe({day:"20260230"},"DAY");
probe({amount:"9999999999.99"},"TARGET_AMOUNT_RANGE");
const missing=clone(input[0]);delete missing.item;
rejects(()=>mapRow(missing),"SCHEMA","missing own property");
const dup=clone(input.slice(0,2));dup[1].id=dup[0].id;
rejects(()=>run(dup),"DUPLICATE_ID","duplicate ID");
const duplicateKey=[clone(input[0]),{...clone(input[0]),id:"R99"}];
const beforeDuplicate=clone(duplicateKey);
rejects(()=>run(duplicateKey),"DUPLICATE_KEY","duplicate K");
same(duplicateKey,beforeDuplicate,"failed batch input unchanged");
const sparse=new Array(1);rejects(()=>run(sparse),"BATCH_SCHEMA","sparse batch");
const doubleFx=[...clone(fxRows),clone(fxRows[0])];
rejects(()=>mapRow(input[0],doubleFx),"FX_RATE","ambiguous rate");
const doubleFactor=[...clone(factorRows),clone(factorRows[0])];
rejects(()=>mapRow(input[0],fxRows,doubleFactor),"UNIT_FACTOR","overlapping factor");
same(fxRows,frozenFx,"rate table unchanged");same(factorRows,frozenFactors,"factor table unchanged");
// Acceptance oracle compares exact literals, so an unchanged total cannot hide a wrong row.
const offset=clone(accepted);offset[0].payload.eurCent="153";offset[1].payload.eurCent="-153";
same(buckets(offset,p=>p.targetCurrency,p=>p.eurCent),{EUR:[10,"196"]},"offset keeps total");
must(JSON.stringify(withoutTrace(offset))!==JSON.stringify(expected),"offset payload detected");
const wrongFactor=clone(accepted);wrongFactor[1].payload.qtyBaseMilli="24000";
same(buckets(wrongFactor,p=>p.targetCurrency,p=>p.eurCent),{EUR:[10,"196"]},"wrong qty keeps money");
must(JSON.stringify(withoutTrace(wrongFactor))!==JSON.stringify(expected),"wrong material factor detected");
const loseZero=accepted.filter(r=>r.id!=="R04");
same(buckets(loseZero,p=>p.targetCurrency,p=>p.eurCent),{EUR:[9,"196"]},"zero omitted keeps sum");
must(JSON.stringify(withoutTrace(loseZero))!==JSON.stringify(expected),"zero row omission detected");
const wrongDefault=clone(accepted);wrongDefault[2].payload.customer="000000";
must(JSON.stringify(withoutTrace(wrongDefault))!==JSON.stringify(expected),"unknown collapsed to zero detected");
same([rounded(3n,2n),rounded(-3n,2n),rounded(1n,3n),rounded(-1n,3n)],
  [2n,-2n,0n,0n],"rounding boundary signs");
same([rounded(1000n,3n)+rounded(1000n,3n),rounded(2000n,3n)],[666n,667n],"row versus group quantity");
same([rounded(3n,2n)+rounded(3n,2n),rounded(6n,2n)],[4n,3n],"row versus group currency");
console.log("PASS "+checks+" checks; 20 rows / 10 accepted / 10 rejected; EUR196 cents; offline only");
```

### 8.1. Điều oracle có và chưa có

`run` trả artifact mới sau khi phân loại, không ghi đích nào. Trùng ID/K là lỗi batch và không có kết quả được bàn giao; các lỗi một dòng được giữ riêng trong rejection manifest. Hàm không sửa input nhưng không mô phỏng transaction SAP, queue, DTP package, parallelism hoặc phục hồi sau mất kết nối.

Khi chạy nguyên khối oracle, kết quả là **79 checks PASS; 20 rows / 10 accepted / 10 rejected; EUR 196 cents**. Các phép thử âm chạy trên bản sao một dòng hoặc một batch nhỏ, không thêm vào 20 dòng chính. Expected không gọi `mapRow`; payload và trace được khai báo bằng literal độc lập. Kiểm tổng chỉ là một lớp phụ sau phép so chi tiết. Kết quả này là tính toán tổng hợp, không phải một lần chạy SAP.

Reference là bảng literal đã kiểm trong bài, không phải parser an toàn cho tham chiếu tùy ý. Mã chỉ phát hiện thiếu/nhiều dòng phù hợp và kiểm factor dương khi được chọn; không có quy trình quản trị phiên bản, ký duyệt, truy cập đồng thời hay chứng minh nguồn tham chiếu thật. Phạm vi ngày chỉ là ba ngày được nhận biết trong fixture, không phải thư viện lịch tổng quát.

Không có xử lý image mode, before/after hoặc delete. Vì dữ liệu là snapshot current item, hai dòng cùng K bị chặn chứ không tự chọn phép SUM/overwrite. Không dùng oracle này nguyên trạng cho luồng delta có nhiều phiên bản hợp lệ cùng K.

### 8.2. Đọc trace để giải thích một sai lệch

Với R09, `fxNum=70700`, `fxDen=500`, kết quả trước làm tròn 141.4 EUR-cent, nên 141. `factorId=UA17_BOX`, quantity 2 BOX thành 20000 base-milli. Nếu dùng nhầm cả reference ngày 16, R09 thành 152 EUR-cent và 24000 base-milli; hai loại sai khác đều có nguyên nhân ngày tham chiếu, không được sửa riêng output để khớp tổng.

Với R10, trace quantity là −1/3 base-milli và `qtyRounded=true`; đích bằng 0 nhưng raw còn −0.001 BAG. `fxRounded=true` riêng vì 1.5 EUR-cent thành 2. Hai dấu vết làm tròn độc lập, không được gom thành một cờ “đã chuyển đổi” rồi bỏ raw.

## 9. Các phản chứng nên có trong hồ sơ kiểm tra

### 9.1. Tổng EUR khớp, từng dòng sai

Tăng R01 từ 152 lên 153 EUR-cent và giảm R02 từ −152 xuống −153 giữ tổng 196. Hai K vẫn có mặt, count 10, currency vẫn EUR. Chỉ đối chiếu expected từng payload mới chỉ rõ hai lỗi. Nếu hai dòng thuộc hai channel khác nhau, kiểm channel cũng phát hiện; nếu lỗi bù cùng channel, tổng channel lại có thể không thấy.

### 9.2. Tiền đúng, lượng sai do factor vật tư

Nhân M-B/BOX với 12 thay vì 6 làm R02 thành 24000 thay 12000 base-milli. EUR đích vẫn 196 vì amount không phụ thuộc quantity trong hợp đồng này. Việc kiểm mỗi doanh thu để chấp thuận cả Transformation vì vậy là thiếu phạm vi.

Không tự tính lại amount bằng đơn giá nhân quantity để ép quan hệ chưa được nguồn cam kết. Một dòng chiết khấu, phí hoặc quantity điều chỉnh có thể cần quy tắc khác. Nếu có yêu cầu so quan hệ amount–quantity, cần expected và dung sai riêng.

### 9.3. Mã và default sai, tổng tiền không đổi

Đổi customer NULL của R03 thành 000000 gộp nghĩa “chưa biết” với khách hàng quan sát thật ở R04. Tiền tổng vẫn 196 nhưng số khách hàng/nhóm không biết sai. Đổi channel của R08 từ PARTNER sang ONLINE cũng giữ tổng 196, song ONLINE tăng 152 và PARTNER mất 152.

Một mã hiển thị “Unknown” có thể là text, sentinel hoặc giá trị vật lý khác nhau. Không khẳng định tất cả phải dùng NULL trong SAP. Quyết định vật lý cần metadata và cách Query thể hiện; điều bắt buộc là không làm mất phân biệt theo hợp đồng đã chọn.

### 9.4. Dòng zero bị bỏ mà không làm lệch tiền

R04 có amount 0 và quantity 0 nhưng là một chứng từ hợp lệ có customer quan sát 000000. Bỏ R04 khiến chỉ còn 9 accepted, EUR vẫn 196. Nếu tiêu chí chỉ là tổng tiền, lỗi đủ dòng bị bỏ sót. R10 còn nguy hiểm hơn: base quantity 0 là kết quả làm tròn raw âm, không phải raw không có giao dịch.

### 9.5. Precision và ngày khác mà kết quả trông gần đúng

Sai một cent không tự được bỏ qua là “rounding”. Trước khi áp dung sai, phải chứng minh cùng input, cùng rate/factor, cùng ngày và cùng điểm làm tròn. Trong R09, sai 11 cent do dùng ngày 16 không phải sai số binary hoặc làm tròn bình thường.

Ngược lại, chênh 1 base-milli giữa hai chính sách round từng dòng và round sau cộng có thể giải thích được bằng hợp đồng. Hồ sơ cần chỉ ra chính sách nào được yêu cầu thay vì ép hai cách phải bằng nhau. Không đặt tolerance quá rộng để che khác chính sách hoặc sai reference.

## 10. Sản phẩm mẫu: hồ sơ kiểm tra đầu-cuối VALUE-03-v1

### 10.1. Bối cảnh, dữ kiện và gói đầu ra

Nhóm báo cáo giả lập cần kiểm giá trị của một snapshot current item từ S4A và S4B trước khi đánh giá một thiết kế Transformation. Đầu vào là đúng 20 raw ở mục 7.1, không có delta hoặc quyền sửa nguồn. Người rà soát phải giải thích vì sao R01/R08 cùng customer/document/item nhưng còn hai K, vì sao R09 dùng ngày khác và vì sao R03/R04/R10 không thể gộp thành “dữ liệu zero”.

Gói bàn giao hoàn chỉnh gồm VALUE-03 raw, LAB-VALUE-v1, LAB-CHANNEL-01, tám rate và bảy factor literal đã dùng, expected từng ID/K ở mục 7.2, trace và rejection manifest. Giữ các artifact tham chiếu bằng ID hoặc version; “dùng tỷ giá hiện tại” không đủ để tái hiện kết quả cũ. Tên hồ sơ VALUE-03-v1 và vai trò Finance Data Reviewer dưới đây là nhãn tổng hợp, không phải ticket, phê duyệt hoặc record thật.

| Thành phần bàn giao | Giá trị/tiêu chí đã chốt trong lab | Bằng chứng phải giữ |
|---|---|---|
| Grain và K | Current item; source/client/company/year/document/item; 20 ID đầu vào, 10 K accepted duy nhất | Raw không đổi và expected K độc lập |
| Disposition | 20 = 10 accepted + 10 rejected; không bỏ dòng lỗi hoặc xuất zero thay thế | R11–R20 có đúng một mã lỗi như mục 7.3 |
| Code/default | Customer UNKNOWN 2; channel DEFAULT_MISSING 1; R04 là 000000/OBSERVED | Payload cùng customerState/channelState, không chỉ text hiển thị |
| Tiền | EUR 196 cent trên accepted; source buckets tách USD/JPY/KWD/EUR | Rate ID/ngày, sourceMinor, fxNum/fxDen và từng EUR-cent |
| Lượng | M-A/EA 38000; M-B/EA 12000; M-C/KG 2505; M-D/EA 666 milli | Material/unit nguồn-đích, factorId và trace quantity |
| Phân bổ | ONLINE 293; STORE −350; PARTNER 152; UNASSIGNED 101 EUR-cent | Count và sum mỗi channel, rồi so từng K để chặn lỗi bù cùng nhóm |
| Độ chính xác | Round mỗi dòng nearest/tie-away; raw nhiều precision hơn hợp đồng bị reject | Signed ties, R05/R06 và mini-case độc lập không cộng vào fixture |
| Quyết định | PASS logic phần kiểm hợp đồng và phân loại; HOLD nghiệm thu đầy đủ 20 dòng làm báo cáo | Rejection còn 10, danh sách SAP chưa kiểm và vai trò nhận hồ sơ giả lập |

Mẫu kết luận đã điền đầy đủ cho gói này:

```text
Scope: VALUE-03, current-item snapshot, 20 raw rows; no SAP execution.
Contract: LAB-VALUE-v1; rateType LAB; target EUR-cent/base-milli.
Disposition: 10 accepted, 10 rejected; all 20 raw payloads retained unchanged.
Accepted: 10 unique full K; every payload and trace matches independent literals.
Target money: EUR 196 cents; no mixed-source-currency sum.
Quantity: M-A/EA 38000, M-B/EA 12000, M-C/KG 2505, M-D/EA 666 milli.
Missing semantics: customer UNKNOWN 2; channel DEFAULT_MISSING 1.
Observed code zero remains customer 000000 at R04.
Result: PASS synthetic contract checks; HOLD full-source reporting acceptance.
Not verified: SAP metadata/release/runtime, true source completeness, permissions,
physical precision/scaling, parallel loading, persistence, operational performance.
```

Hồ sơ thật còn cần quyền xem, chủ sở hữu và thời hạn lưu raw phù hợp. Không gửi hoặc giữ số tài khoản, thông tin khách hàng hay credential để phục vụ một ví dụ chuyển mã. Fixture ở đây không có dữ liệu cá nhân và không cấp quyền truy cập record thực.

Khi thiếu bằng chứng về release/runtime hoặc field đích, đánh dấu **chưa xác minh**. Tài liệu Editing Rule Details trong bộ SAP BPC version for BW/4HANA và Creating Transformations bản 2021 đều nêu điều kiện cho phép currency/unit conversion trong phạm vi tương ứng. Đây là cổng xác minh tính áp dụng, không phải lệnh mở cài đặt hay bảo đảm mọi rule chạy giống nhau; không dùng tài liệu BPC để xác nhận một landscape BW/4HANA khác. [SAP Help: Editing Rule Details, phạm vi SAP BPC](https://help.sap.com/docs/SAP_BPC_VERSION_BW4HANA/dd104a87ab9249968e6279e61378ff66/3dd4fc18aacf40cdaf97da0fa48b847a.html), [Creating Transformations, bản 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/4a1df3235c171b40e10000000a42189c.html?locale=en-US&state=PRODUCTION&version=2021.00)

Không tự đổi metadata, sửa mã nguồn SAP, nạp lại DTP hoặc cập nhật reference khi phát hiện lệch trong hồ sơ. Bài dừng ở quyết định logic và evidence còn thiếu; các hành động vận hành cần scope và phê duyệt riêng.

### 10.2. Vì sao chọn thiết kế này?

1. **Giữ raw cạnh giá trị đổi.** R10 có đích quantity zero nhưng raw âm khác zero; chỉ giữ đích sẽ làm mất nguyên nhân và khả năng tính lại. ID reference và trace đủ để người khác kiểm phép toán mà không cần kết nối SAP.
2. **Tách K khỏi mã phân tích.** R01/R02/R08 cùng customer chuẩn hóa không cho phép dedup. Namespace và item giữ đúng dòng chứng từ; các biến đổi code không được thay danh tính giao dịch.
3. **Chốt context trước phép nhân.** M-A/BOX đổi factor theo ngày, M-B/BOX có factor khác cùng ngày. Chọn theo tên unit hoặc rate mới nhất sẽ cho số trông hợp lệ nhưng sai quantity/tiền.
4. **Giữ trạng thái thiếu riêng.** UNKNOWN của customer và DEFAULT_MISSING của channel trả lời hai câu hỏi khác nhau; giữ cờ trạng thái tránh biến “chưa biết” thành customer 000000 thực có ở R04.
5. **Dùng expected chi tiết trước tổng.** EUR 196 có thể còn đúng khi offset R01/R02, bỏ R04 hoặc đổi channel R08. Kiểm K/payload/trace đi trước bucket; bucket dùng để giải thích tác động, không làm expected thay thế.

### 10.3. Ngoại lệ và tiêu chí Given–When–Then

Nếu R17 không có tỷ giá ngày 18, giữ FX_RATE và raw gốc; không lấy ngày 17 gần nhất để hoàn tất báo cáo. Nếu R13 blank, giữ CHANNEL_CODE chứ không tái dùng chính sách chỉ dành cho NULL. Nếu người rà soát nhận một candidate có tổng EUR 196 nhưng bỏ R04, kết luận FAIL completeness trên phần accepted dù tiền khớp. Cả ba là quyết định hồ sơ, không phải chỉ thị sửa nguồn hay chạy lại DTP.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đúng 20 raw và LAB-VALUE-v1 cùng các bảng reference literal | Phân loại rồi so expected | Đủ 10 accepted/10 rejected; raw giữ nguyên, 10 K accepted duy nhất và tất cả payload/trace khớp |
| AC2 | R03, R04, R10 và raw lỗi R13/R15 | Kiểm ý nghĩa thiếu/zero | UNKNOWN 2/default channel 1; R04 còn OBSERVED 000000; R10 còn raw âm; lỗi blank/amount thiếu không bị lấp |
| AC3 | R01/R09 cùng USD 1.01 nhưng ngày khác; R01/R02 khác material | Chọn reference và tính từng dòng | EUR-cent 152/141 theo đúng ngày; quantity 24000/12000 base-milli theo đúng material, không dùng chung BOX factor |
| AC4 | R05/R06 và hai mini-case rounding độc lập | Kiểm signed ties và điểm round | Tiền ±302 đối xứng; M-D hai dòng đạt 666, không 667; mini-case tiền 4 khác 3 và không cộng vào 196 |
| AC5 | Candidate offset, đổi customer NULL hoặc bỏ zero | So K/payload/trace và bucket | FAIL theo lỗi cụ thể dù tổng EUR vẫn 196; không sửa expected cho candidate qua kiểm |
| AC6 | Oracle PASS nhưng còn R11–R20 reject và chưa có evidence SAP thật | Viết kết luận bàn giao | Chỉ PASS logic fixture, HOLD nguồn đầy đủ; SAP metadata/scale/quyền/runtime chưa xác minh và không có thao tác thực |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ép item `001` hoặc customer thành number trước kiểm | Mất biểu diễn nguồn; không chứng minh được mã gốc | Giữ primitive string, kiểm miền trước conversion và so K/raw sau mapping |
| Cho S4B/01 dùng mapping ONLINE của S4A | Bỏ source khỏi lookup; PARTNER bị chuyển sai dù EUR sum khớp | Tra source+channel và kiểm R08=PARTNER/152 EUR-cent cùng count từng nhóm |
| Gộp customer NULL, raw `0` và blank thành `000000` | Không biết và quan sát thật bị nhập; lỗi miền bị che | NULL giữ UNKNOWN, `0` OBSERVED; blank CUSTOMER_CODE, không lấp chung |
| Dùng cùng scale 2 cho mọi currency | JPY/KWD sai bậc hoặc precision; tổng đổi tiền không còn cùng phép tính | Parse theo scale nguồn đã chốt, giữ sourceMinor và so R03/R05/R06 trước tính tổng |
| Mọi BOX nhân 12, hoặc chỉ đổi nhãn thành EA | Bỏ material/ngày; lượng sai nhưng tiền vẫn 196 | Chọn đúng factor duy nhất theo material/unit/day; R02 dùng 6, R09 dùng 10 |
| Thiếu rate ngày 18 thì lấy ngày gần nhất | Tự thay hợp đồng để giảm reject; mất khả năng tái hiện | Giữ FX_RATE và raw R17; chỉ thay contract/reference ở một quyết định có thẩm quyền riêng, chưa thực hiện trong bài |
| Giải thích mọi chênh 1 cent/milli bằng tolerance | Che sai ngày/factor hoặc khác điểm round | So input/context/tử-mẫu/điểm round trước; kiểm signed ties và 666 so với 667 theo từng chính sách |
| Tổng EUR 196 đúng nên bỏ so chi tiết hoặc dòng zero | Offset và mất R04 không làm lệch sum; quantity/channel có thể sai riêng | So đủ K/payload/trace, count và bucket; giữ R04 cùng R10 dù lượng đích 0 |

## Bài thực hành

### Bài 1. Phân biệt cùng mã với cùng chứng từ

Đầu vào: R01, R02, R04 và R08. Viết K đầy đủ và customer đích của mỗi dòng. Giải thích cặp nào cùng customer nhưng khác K, cặp nào cùng document/item nhưng khác source. Đầu ra: bảng bốn dòng và một kết luận về việc có được dedup theo customer hay không.

### Bài 2. Thiếu không phải zero

Đầu vào: R03, R04, R10, R13 và R15. Phân loại từng trường customer/channel/amount/quantity liên quan thành quan sát thật, unknown, default có lý do hoặc reject. Đầu ra: năm quyết định có trạng thái và số dòng customer UNKNOWN/channel DEFAULT_MISSING trong accepted chính. Không đếm các ca rejected vào nhóm default.

### Bài 3. Tính tiền bằng scale nguồn

Đầu vào: R01, R03, R05, R06 và R09 cùng bảng rate. Tự tính source minor, tử/mẫu trước làm tròn, EUR-cent. Đầu ra: bảng năm dòng; giải thích vì sao R01 và R09 khác nhau, vì sao R05/R06 phải đối xứng dấu trong hợp đồng lab.

### Bài 4. Tính lượng và ảnh hưởng hiệu lực

Đầu vào: R01, R02, R07 và R09, bảng factor. Tính base-milli và tổng riêng M-A/EA, M-B/EA của **toàn accepted**, không chỉ bốn dòng được nhắc. Sau đó thay factor R02 thành 12 và factor R09 thành 12 trong hai ca độc lập. Đầu ra: kết quả đúng và mức lệch quantity của mỗi ca; cho biết EUR có đổi không.

### Bài 5. Hai điểm làm tròn

Đầu vào: R05 và R06 có quantity 1 BAG mỗi dòng; mini-case độc lập hai USD 0.01 ở tỷ giá 3/2. So round từng dòng với round sau cộng. Thêm R10 để giải thích vì sao quantity đích 0 vẫn không phải delete. Đầu ra: hai cặp kết quả với đơn vị, cùng một câu về điểm chốt làm tròn; không cộng mini-case tiền vào 196 EUR-cent của fixture.

### Bài 6. Phản chứng tổng đúng

Đầu vào: accepted chuẩn và ba ứng viên độc lập: (a) R01+1/R02−1 EUR-cent, (b) customer NULL của R03 thành 000000, (c) bỏ R04. Đầu ra: count và EUR sum của từng ca, lớp kiểm phát hiện, lớp kiểm bị qua mặt, và quyết định nghiệm thu. Không sửa expected để nhận một ứng viên.

### Bài 7. Dự đoán mã lỗi trước khi chạy

Đầu vào: toàn R11–R20. Dự đoán mã lỗi và quy tắc liên quan. Sau đó xét currency `new String("USD")`, amount kiểu number 1.01, customer `"1234567"`, source S4B/channel 02. Đầu ra: mười mã fixture và bốn mã probe; nêu trường hợp nào có thể dùng default theo hợp đồng hiện có.

### Bài 8. Viết phiếu kiểm tra ngắn

Đầu vào: toàn VALUE-03 và kết quả đã tính. Viết phiếu tối đa 14 dòng có contract/version, phạm vi, accepted/rejected, kiểm từng K/trace, tiền, lượng, missing/default, một ca phản chứng và các lớp SAP chưa kiểm. Đầu ra không được nói đã nạp SAP, đã kiểm quyền thật hoặc đã thay reference. Một câu kết luận PASS phải giới hạn rõ phạm vi.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và lý do cho tám bài thực hành</summary>

### Đáp án 1

K lần lượt là `[S4A,100,1000,2026,8101,001]`, `[S4A,100,1000,2026,8101,002]`, `[S4A,100,1000,2026,8103,001]`, `[S4B,100,1000,2026,8101,001]`, mọi phần là chuỗi. Customer lần lượt 000123, 000123, 000000, 000123. R01/R02/R08 cùng customer đã chuẩn hóa nhưng không phải cùng dòng chứng từ. R01/R08 cùng document/item nhưng khác source. Không dedup theo customer hoặc document/item thiếu namespace.

### Đáp án 2

R03 customer NULL giữ UNKNOWN; channel NULL thành UNASSIGNED/DEFAULT_MISSING; amount 101 JPY và quantity 1250 G là quan sát thật. R04 customer `0` là 000000/OBSERVED; amount 0 và quantity 0 đều biết bằng 0. R10 customer NULL là UNKNOWN; quantity nguồn −0.001 BAG không thiếu, đích 0 do làm tròn; amount 0.01 USD vẫn đổi thành 2 EUR-cent. R13 blank channel bị CHANNEL_CODE, không default. R15 amount NULL bị AMOUNT_MISSING, không ghi 0. Accepted có 2 customer UNKNOWN và 1 channel DEFAULT_MISSING.

### Đáp án 3

| id | source minor | Tử/mẫu của EUR-cent | EUR-cent |
|---|---:|---|---:|
| R01 | 101 USD-cent | 30300/200 | 152 |
| R03 | 101 JPY | 10100/100 | 101 |
| R05 | 1005 KWD-milli | 301500/1000 | 302 |
| R06 | -1005 KWD-milli | -301500/1000 | -302 |
| R09 | 101 USD-cent | 70700/500 | 141 |

R09 dùng ngày 17 với 7/5, R01 dùng ngày 16 với 3/2. Rounding nearest/tie-away cho hai số đối nhau ra hai kết quả đối nhau. Đây là yêu cầu lab; khi chưa xác minh rounding của hiện thực SAP không được tự nói hai runtime đã tương đương.

### Đáp án 4

R01=24000, R02=12000, R07=−6000, R09=20000 base-milli EA. Toàn accepted M-A có thêm R04=0 nên đạt 38000 milli EA; M-B đạt 12000 milli EA. Factor sai của R02 làm M-B thành 24000, tăng 12000 milli EA. Factor sai của R09 làm R09 thành 24000 và M-A thành 42000, tăng 4000 milli EA. Hai ca độc lập đều giữ tiền EUR 196 cent vì không có phép tính amount từ quantity trong hợp đồng. So từng quantity và factorId phát hiện, tổng tiền không phát hiện.

### Đáp án 5

Hai quantity M-D 1 BAG: từng dòng 333, cộng 666 base-milli; đổi 2 BAG rồi round cho 667. Hai USD 0.01: từng dòng 2, cộng 4 EUR-cent; đổi tổng 0.02 USD cho 3 EUR-cent. Hai so sánh có điểm làm tròn khác nhau, không phải cùng phép tính bắt buộc bằng nhau. R10 quantity chính xác −1/3 base-milli thành 0, còn K/raw/trace và amount 2 EUR-cent; không xóa dòng hoặc coi là unknown.

### Đáp án 6

(a) Vẫn 10 dòng/EUR 196 cent, hai payload tiền sai; tổng tiền bị qua mặt, expected từng K bắt. (b) Vẫn 10 dòng/EUR 196 cent, một payload customer và trạng thái ý nghĩa mâu thuẫn; tiền và count không bắt, expected payload cùng thống kê UNKNOWN bắt. (c) Còn 9 dòng/EUR 196 cent; count và missing K của R04 bắt, tổng tiền vẫn qua. Cả ba FAIL theo hợp đồng. Một sửa đổi có vẻ nhỏ nhưng làm mất phân biệt là lỗi nghiệp vụ trong scope này, không có quyền sửa nguồn để hợp thức hóa.

### Đáp án 7

R11: CURRENCY; R12: CUSTOMER_CODE; R13: CHANNEL_CODE; R14: UNIT_FACTOR; R15: AMOUNT_MISSING; R16: QTY_DECIMAL; R17: FX_RATE; R18: AMOUNT_DECIMAL; R19: MATERIAL; R20: CURRENCY. Bốn probe lần lượt là CURRENCY, AMOUNT_TYPE, CUSTOMER_CODE, CHANNEL_CODE. Không ca nào được default theo hợp đồng hiện tại. Chỉ channel NULL có default UNASSIGNED và customer NULL giữ UNKNOWN, cả hai đều không biến lỗi hoặc mã lạ thành dữ kiện hợp lệ.

### Đáp án 8

Một phiếu 12 dòng đáp ứng đề có thể viết như sau; chủ thể được nhắc là vai trò giả lập:

```text
Phiếu VALUE-03-v1; người rà soát giả lập: Finance Data Reviewer.
Contract LAB-VALUE-v1; rateType LAB; references literal, không dùng hiện tại.
Scope current item: S4A/S4B, client 100, company 1000, year 2026; K sáu phần.
20 raw = 10 accepted + 10 rejected; raw giữ nguyên; lỗi R11–R20 có manifest.
Accepted 10 K duy nhất; payload và trace khớp expected độc lập từng ID/K.
Tiền nguồn tách USD/JPY/KWD/EUR; tiền đích EUR 196 cent.
Lượng milli: M-A/EA 38000; M-B/EA 12000; M-C/KG 2505; M-D/EA 666.
Channel EUR-cent: ONLINE 293/STORE −350/PARTNER 152/UNASSIGNED 101.
Customer UNKNOWN 2; channel DEFAULT_MISSING 1; R04 OBSERVED 000000 còn.
Offset R01+1/R02−1 giữ EUR 196 nhưng 2 payload sai, nên candidate FAIL.
Chưa kiểm metadata/scale vật lý/release/runtime/nguồn đầy đủ/quyền SAP thật.
PASS logic fixture; HOLD nghiệm thu đầy đủ nguồn; không có thao tác SAP.
```

Các nhãn gọn trong phiếu phải đi cùng định nghĩa ở hồ sơ, không thay tên field thật. Có thể viết rộng hơn trong giới hạn 14 dòng; “Transformation SAP đã đúng” không hợp lệ vì vượt bằng chứng. Mười rejected vẫn tồn tại dù bộ phân loại đã kiểm PASS.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phép đệm `123` thành `000123` đúng trong lab không chứng minh có thể trim/uppercase mọi mã?
2. Kết quả target có đủ mười dòng và EUR 196 đã chứng minh quantity đúng chưa? Cần thêm bằng chứng gì?
3. Tại sao một default có lý do vẫn phải khác giá trị nguồn OBSERVED, ngay cả khi cùng text hiển thị?
4. Giữ EUR đã đổi nhưng bỏ source currency/amount và reference ID làm mất khả năng kiểm nào?
5. Tại sao ba trạng thái raw quantity 0, raw âm rất nhỏ và thiếu quantity không được gộp vì target đều có thể trông như 0?
6. Khi reference có hai dòng cùng phù hợp, vì sao không chọn dòng đầu tiên để giữ dòng báo cáo?
7. Sau khi toàn oracle PASS, điều gì vẫn ngăn kết luận toàn nguồn đã được nghiệm thu và Transformation SAP đã đúng?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Đệm được LAB-CODE-01 quy định cho một miền chữ số/độ dài cụ thể. Mã khác có thể phân biệt case hoặc số không; phải có hợp đồng miền và kiểm tương đương danh tính, không suy từ một ví dụ.
2. Chưa. R02 dùng nhầm factor 12 vẫn giữ tiền 196; cần expected quantity từng K, material/source-unit/base-unit, factorId/ngày và các bucket lượng đúng đơn vị.
3. Default diễn tả chính sách xử lý dữ liệu thiếu, không phải một quan sát nguồn. Giữ state/lý do giúp đếm ảnh hưởng và phân biệt UNKNOWN của R03 với mã 000000 OBSERVED của R04.
4. Không kiểm lại được scale nguồn, ngày/cặp/type chuyển đổi, điểm round hoặc nguyên nhân sai. Giữ cặp nguồn-đích và trace cho phép giải trình, nhưng không tự chứng minh rate thật được phê duyệt.
5. Raw 0 là biết bằng zero; R10 âm khác zero mất phần nhỏ do precision; NULL thiếu thì QTY_MISSING. K/raw/state/trace giữ ba ý nghĩa, không dùng target 0 làm dấu xóa hoặc nguồn đầy đủ.
6. Hai dòng cho biết cardinality/effectivity chưa rõ; chọn đầu phụ thuộc thứ tự và che mâu thuẫn reference. Lab yêu cầu đúng một, nên reject FX_RATE hoặc UNIT_FACTOR rồi giữ evidence, không tự sửa bảng.
7. PASS chỉ nói hàm và hợp đồng tổng hợp phù hợp expected đã kê. Còn 10 reject, cùng bằng chứng tính đầy đủ nguồn, metadata/precision thực, release/runtime và quyền SAP chưa được kiểm; không dùng PASS ấy làm phê duyệt vận hành.

</details>

## Checklist nghiệm thu

- [ ] Grain current-item snapshot và K sáu phần có namespace được ghi rõ; customer/channel không được dùng dedup giao dịch.
- [ ] Mã/item giữ primitive string và raw; đệm LAB-CODE-01 không bị gọi là bằng chứng đã chạy ALPHA hoặc conversion exit SAP.
- [ ] NULL, blank, UNKNOWN, DEFAULT_MISSING và OBSERVED zero có quyết định riêng; R03/R04/R10 và rejection R13/R15 được giải thích.
- [ ] Amount–currency–scale nguồn và quantity–material–unit được kiểm cùng nhau, giữ cả cặp nguồn-đích.
- [ ] Rate đúng ngày/cặp/type và factor đúng material/unit/hiệu lực; thiếu/nhiều reference không có fallback ngầm.
- [ ] Precision đầu vào, bound lab, phân số và round từng dòng nearest/tie-away được chốt; ±tie và 666/667 có expected riêng.
- [ ] Phân hoạch đủ 20 raw = 10 accepted + 10 rejected; mỗi lỗi có ID/mã đúng, raw và bảng tham chiếu không bị sửa.
- [ ] Mười K accepted duy nhất khớp toàn payload/trace độc lập; R04 zero còn, R10 raw âm và cờ round còn.
- [ ] EUR đích 196 cent và source buckets USD 203/JPY 101/KWD 0/EUR −200 giữ đơn vị riêng, không tạo tổng nguồn chéo currency.
- [ ] Bốn bucket material/unit và bốn channel khớp cả count/sum; các ca bù trừ, sai factor, default hoặc mất zero không được nghiệm thu nhầm.
- [ ] Hồ sơ ghi rejection chưa xử lý và HOLD nghiệm thu đầy đủ nguồn, tách khỏi PASS logic fixture; evidence thật nếu có phải đúng quyền/vòng đời được phép.
- [ ] Kết luận không khẳng định đã kiểm metadata/scale vật lý/runtime/quyền SAP, không tạo kết nối, nạp, sửa reference, activation hoặc publish.

Điểm quan trọng không phải nhớ 196 hay một mã lỗi. Người học cần giải thích được tại sao mỗi giá trị tồn tại, đã đổi theo tham chiếu nào, đã mất precision ở đâu, và phép đối soát nào vẫn bị qua mặt khi một tổng trông đúng. Đó là cơ sở để dùng chức năng chuẩn mà vẫn kiểm được kết quả, thay vì tin một rule vì nó có tên quen thuộc.

## Tài liệu tham khảo

Các trang SAP Learning hỗ trợ khái niệm, không bảo đảm tên điều khiển/tính năng giống mọi release. Các trang Help có lịch sử sản phẩm hoặc tham số `latest` phải được đối chiếu với release thực trước hiện thực. Với Help chỉ có nội dung được chỉ mục khi đọc, bài chỉ dựa vào khẳng định phạm vi hẹp đã nêu; không giả đã thử giao diện hoặc runtime. Fixture, rate/factor, chính sách default, rounding và tất cả expected là thiết kế tổng hợp riêng của bài.

1. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): rule types, lookup, đầu vào/đầu ra và giới hạn cần kiểm.
2. [SAP Learning — Defining Key Figures](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/defining-key-figures_ebc89e0b-cf6e-4f2d-b871-46b3d335fca2): tham chiếu currency/unit cho Amount/Quantity.
3. [SAP Learning — Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb): vị trí chuyển đổi, giữ nguồn cạnh đích và context chuyển đổi.
4. [SAP Help — Conversion Routines in the BW System, tài liệu lịch sử](https://help.sap.com/saphelp_ewm900/helpdata/en/4a/116c7866fb1b40e10000000a42189c/content.htm?no_cache=true): đối chiếu biểu diễn và nơi áp dụng conversion routine; trang SAP Help lịch sử, không dùng làm xác nhận mọi BW/4HANA release.
5. [SAP Help — Currency Translation During Transformation, tài liệu lịch sử](https://help.sap.com/saphelp_snc70/helpdata/en/4a/27af0d81661d10e10000000a42189b/content.htm?no_cache=true): nguyên tắc nguồn/đích và translation type; chỉ hỗ trợ khái niệm lịch sử, không xác nhận runtime hoặc tùy chọn của release thật.
6. [SAP Help — Editing Rule Details, phạm vi SAP BPC version for BW/4HANA](https://help.sap.com/docs/SAP_BPC_VERSION_BW4HANA/dd104a87ab9249968e6279e61378ff66/3dd4fc18aacf40cdaf97da0fa48b847a.html): điều kiện khai báo chuyển đổi trong bộ tài liệu BPC; không khái quát thành bằng chứng hỗ trợ cho landscape khác.
7. [SAP Help — Creating Transformations, phiên bản 2021.00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/4a1df3235c171b40e10000000a42189c.html?locale=en-US&state=PRODUCTION&version=2021.00): nguồn tham khảo có giới hạn release về Transformation/runtime, không phải bằng chứng cấu hình thật.
