# Truy vết chênh lệch từ tổng công ty về từng khóa chứng từ

> **Trọng tâm bài học:** đi từ một sai lệch tổng hợp xuống đúng khóa dòng, rồi nối khóa đó với bằng chứng nguồn, lượt nạp, phép biến đổi và phiên báo cáo. **Nguyên tắc cốt lõi:** tổng tiền khớp không chứng minh dữ liệu đã đúng; chỉ kết luận sau khi cùng ngữ nghĩa, biên dữ liệu và quyền, đủ tập khóa, đúng số tiền từng khóa và giải thích được nơi sai lệch xuất hiện đầu tiên.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập hợp đồng đối chiếu để số tổng nguồn và đích có cùng căn cứ trước khi tính chênh lệch.
2. Phân rã delta theo công ty, tập khóa và từng field mà không để hai lỗi trái dấu che nhau.
3. Dùng số dòng vật lý, khóa duy nhất, tổng dương/âm và phép so hai phía để phân biệt thiếu, thừa, trùng và sai giá trị.
4. Lần theo khóa từ báo cáo về nguồn SAP và nhật ký nạp, tách quan sát thực tế khỏi giả thuyết nguyên nhân.
5. Lập hồ sơ lỗi–sửa–retest có phạm vi, giữ nguyên bằng chứng và kiểm quyền trước khi đề nghị công bố lại.

## 1. Truy vết chênh lệch là đi tìm dòng, không đi tìm một khoản bù

Một báo cáo ghi doanh thu toàn bộ là 120 triệu đồng. Nguồn cũng là 120. Nếu dừng ở đó, người kiểm thử có thể bỏ qua việc công ty A bị ghi thừa 120 và công ty B bị thiếu đúng 120. Hai sai lệch cộng lại bằng 0 nhưng không tự chữa cho nhau: người quản lý từng công ty vẫn nhận thông tin sai và không thể truy về đủ chứng từ.

Chuỗi cần chứng minh là:

```text
Cùng hợp đồng đối chiếu
→ số tổng theo công ty và mã tiền
→ chênh tập khóa
→ số tiền và thuộc tính trên từng khóa
→ tầng đầu tiên không còn khớp với đầu vào hợp lệ
→ quy tắc/lượt chạy gây lệch
→ sửa đúng nguyên nhân và kiểm tra lại
```

Phép so nguồn–đích trả lời **cái gì khác nhau**. Lineage và log giúp trả lời **sự khác nhau đi qua đâu**. Chỉ khi có bằng chứng ở ranh giới liên quan mới kết luận **vì sao khác nhau**. Không nhìn một dòng thiếu ở báo cáo rồi khẳng định ngay extractor đã bỏ dòng; dòng có thể đã được nhận nhưng bị filter, join, quyền, công thức hoặc phiên tiêu thụ loại bỏ.

### 1.1. Quy ước dấu phải được viết một lần và dùng nhất quán

Bài dùng:

```text
Delta = Giá trị đích − Giá trị nguồn
```

- Delta dương: đích cao hơn nguồn theo hợp đồng đang xét.
- Delta âm: đích thấp hơn nguồn theo hợp đồng đang xét.
- Delta bằng 0: hai giá trị đang so bằng nhau, chưa chứng minh tập dòng hay field khác đúng.

Ví dụ dòng nguồn là −120 nhưng không có ở đích: đóng góp vào cầu nối đối chiếu là `0 − (−120) = +120`. Đó là **thiếu một dòng âm**, không phải bằng chứng đã có thêm một dòng doanh thu dương. Dấu delta và dấu nghiệp vụ là hai khái niệm khác nhau.

Số 0 cho phía không có dòng chỉ được dùng trong **phép tính cầu nối đối chiếu** sau khi đã xác minh trạng thái thiếu/thừa. Không tự biến amount NULL, một lỗi truy cập hoặc một truy vấn không thực thi thành số 0 hợp lệ.

### 1.2. Sản phẩm đầu ra cần có thể bác bỏ kết luận ban đầu

Một hồ sơ hữu ích không chỉ viết “đã khớp sau chạy lại”. Nó phải chỉ ra:

- Chuẩn nguồn nào, phiên đích nào, công thức và danh tính nào được so.
- Những khóa thiếu/thừa/trùng hoặc sai field trước sửa.
- Dòng đó có hoặc không có ở từng tầng, cùng bằng chứng thời điểm/lượt chạy.
- Quy tắc hoặc điều kiện nào được thay đổi, ai có trách nhiệm xác nhận.
- Số kỳ vọng và số quan sát sau sửa, gồm ca phát lại và quyền.
- Phạm vi chưa thử, thay vì biến một lần khớp fixture thành chứng nhận toàn hệ thống.

Không tạo một chứng từ giả hoặc một dòng điều chỉnh tại báo cáo để làm delta về 0. Khi ba dòng còn thiếu là nguyên nhân, sản phẩm phải chứng minh ba dòng ấy được thu nhận và áp dụng đúng, không chỉ tạo một con số bằng tổng của chúng.

## 2. Khóa hợp đồng trước khi phân rã delta

### 2.1. Hai tổng chỉ so được khi cùng câu hỏi

| Thành phần | Phải ghi rõ | Rủi ro nếu bỏ qua |
|---|---|---|
| Chỉ tiêu | Measure, công thức, quy tắc nhận dòng gốc/đảo | So phát sinh với số dư hoặc tự loại bản gốc |
| Ngữ nghĩa thời gian | Ngày hạch toán, kỳ báo cáo, năm tài chính nguồn | Lấy ngày nhập hay ngày tải thay ngày nghiệp vụ |
| Biên dữ liệu | Chuẩn nguồn có bằng chứng và phiên đích cố định | Nguồn đã đổi trong lúc so, delta không còn cùng trạng thái |
| Phạm vi | Hệ thống, sổ, công ty, trạng thái và điều kiện hợp lệ | So nguồn rộng hơn đích hoặc ngược lại |
| Hạt và khóa | Những thành phần nhận diện duy nhất một dòng | Ghép nhầm chứng từ giữa công ty/năm/hệ thống |
| Tiền và scale | Mã tiền, vai trò amount, đơn vị trình bày | So triệu VND với VND hoặc trộn loại tiền |
| Quyền | Danh tính thực tế ở từng đường đọc | Coi dữ liệu ngoài quyền là thiếu ở đích |
| Phiên mô hình | Query/model, mapping/filter và phiên công bố | Dùng cấu hình mới giải thích số được tạo bởi cấu hình cũ |

Trong triển khai thực, ghi đúng edition, release, đối tượng nguồn được phép dùng và đường tích hợp. Việc một CDS dùng được cho phân tích hoặc value help không tự chứng minh nó được hỗ trợ cho extraction. Tài liệu của SAP phân biệt mục đích sử dụng qua metadata/capability; dự án phải xác minh chính nguồn và tuyến đang dùng.

### 2.2. Khóa DT-06 khác với một khẳng định chung về mọi journal item SAP

Bài sử dụng đúng khóa của tình huống học tập:

```text
(SourceSystem, CompanyCode, FiscalYear, AccountingDocument, LineItem)
```

Sổ `0L` đã cố định trong phạm vi; khi cho phép nhiều sổ hoặc nhiều loại item, phải kiểm lại hạt và khóa của nguồn thực. Không mặc định năm thành phần trên luôn là primary key đầy đủ của mọi CDS, API hoặc bảng journal item. Trong SAP, cùng số chứng từ có thể cần mã công ty và năm để nhận diện; cấp dòng còn phụ thuộc đối tượng và loại dòng đang đọc.

Giữ mã chứng từ/dòng theo kiểu phù hợp metadata, không tự chuyển sang số rồi mất số 0 đầu. Không ghép khóa bằng nối chuỗi không có quy tắc: `AB|C` và `A|BC` không được trở thành cùng một định danh. Phép so trong bài nối từng thành phần khóa, không nối theo amount hay theo chuỗi tham chiếu hóa đơn.

### 2.3. Mốc 18:00 là hợp đồng đối chiếu, không phải checkpoint tự tạo

Đối với DT-06:

- Kỳ báo cáo là 06/2026 theo ngày hạch toán; năm tài chính của bốn dòng là 2026.
- Sổ 0L; múi giờ Việt Nam; số tiền trình bày bằng **triệu VND**.
- Chuẩn được kiểm tại mốc 18:00 ngày 30/06/2026.
- L1, L2, L3 là nhãn các lượt trong nhật ký thử, không phải tên request hay token delta chuẩn của SAP.
- `SOURCE_C18` và `TARGET_BEFORE` dưới đây là tên logic cho bằng chứng bất biến của bài, không phải tên bảng/view chuẩn SAP.

Khi chạy thật, phải chỉ ra cách thu bằng chứng nguồn nhất quán, định danh request/run/subscriber hoặc biên tương ứng, phần đã áp dụng bền vững và phiên công bố. Không lấy `PostingTime <= 18:00` làm cơ chế CDC tổng quát: thay đổi cũ, timestamp trùng, thời điểm commit và khả năng truy vấn lịch sử còn phụ thuộc nguồn.

Nếu không thể căn chỉnh hai phía cùng biên, ghi **HOLD: chưa đủ căn cứ so cùng trạng thái**. Nếu chuẩn C18 đã xác minh mà đích được tuyên bố là C18 chỉ có một khóa, đó là **FAIL độ đầy đủ**, không nên dùng HOLD để che lỗi đã biết.

## 3. Ví dụ hoàn chỉnh: tổng 120 nhưng ba dòng thiếu

### 3.1. Bộ chứng từ tự chứa

Tất cả các dòng dưới đây đã ghi sổ, cùng VND, không thuế và không chuyển tỷ giá. Dấu âm của bản đảo đã nằm trong amount; không đảo dấu thêm lần nữa.

| Nhãn trong bài | Hệ | Công ty | Năm | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Triệu VND | Lượt dự kiến |
|---|---|---|---:|---|---|---|---:|---|
| K1 | S1 | A | 2026 | 61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | S1 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | S1 | B | 2026 | 62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | S1 | B | 2026 | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng quy tắc lọc âm loại nhầm K2. L3 dự kiến đọc sau 17:30 đến hết 18:00 nhưng bị bỏ qua khi tác vụ dừng. Trước sửa, đích chỉ có K1. Bài không bổ sung quantity, mã loại chứng từ SAP hay mã kỳ tài chính chưa được cung cấp; chúng không cần thiết cho phép truy vết này.

Kết quả chuẩn nguồn C18:

```text
A = 120 − 120 = 0;             2 dòng, 2 khóa
B = 75 + 45 = 120;            2 dòng, 2 khóa
Toàn bộ = 120 triệu VND;      4 dòng, 4 khóa
Tổng dương = 120 + 75 + 45 = 240
Tổng âm = −120
```

### 3.2. Đi từ tổng xuống công ty

| Phạm vi | Nguồn: dòng | Nguồn: ròng | Đích trước sửa: dòng | Đích trước sửa: ròng | Delta đích−nguồn |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 1 | 120 | +120 |
| B | 2 | 120 | 0 | 0 trong cầu nối | −120 |
| Tổng | 4 | 120 | 1 | 120 | 0 |

Không được diễn giải hàng B thành “B không phát sinh”. Nguồn có hai dòng B; đích chưa có chúng. Cũng không thể diễn giải hàng A chuẩn bằng 0 thành “A không có chứng từ”: A có hai dòng bù trừ.

Kiểm tra dấu tạo thêm bằng chứng:

| Số kiểm soát | Nguồn C18 | Đích trước sửa | Delta |
|---|---:|---:|---:|
| Số dòng vật lý | 4 | 1 | −3 |
| Số khóa dòng duy nhất | 4 | 1 | −3 |
| Tổng dương, triệu VND | 240 | 120 | −120 |
| Tổng âm, triệu VND | −120 | 0 | +120 |
| Tổng ròng, triệu VND | 120 | 120 | 0 |

Hai dòng sai lệch ở tổng dương/âm giải thích vì sao ròng không thay đổi. Tuy nhiên chúng vẫn chưa chỉ ra chính xác khóa nào thiếu. Bước tiếp theo phải so tập khóa theo cả hai phía, không dừng ở bảng công ty.

### 3.3. Phân rã xuống khóa và loại khác biệt

| Khóa rút gọn | Nguồn | Đích | Phân loại | Đóng góp delta triệu VND | Ý nghĩa |
|---|---:|---:|---|---:|---|
| S1/A/2026/61001/10 | +120 | +120 | MATCH | 0 | K1 đã có đúng amount |
| S1/A/2026/61002/10 | −120 | Không có | MISSING_TARGET | +120 | Thiếu bản đảo của A |
| S1/B/2026/62001/10 | +75 | Không có | MISSING_TARGET | −75 | Thiếu chứng từ B thứ nhất |
| S1/B/2026/62002/10 | +45 | Không có | MISSING_TARGET | −45 | Thiếu chứng từ B thứ hai |

Cầu nối kiểm tra chéo:

```text
Delta_A = +120
Delta_B = −75 − 45 = −120
Delta_toan_bo = +120 − 75 − 45 = 0
Đích trước sửa 120 + tác động phục hồi (−120 +75 +45) = 120
```

Đóng góp delta toàn bộ bằng 0 nhưng có **ba khóa lỗi**. Nếu chỉ lưu những nhóm có net delta khác 0 rồi tiếp tục gom toàn bộ, có thể lại xóa mất phát hiện. Hồ sơ phải giữ số khóa lỗi và chi tiết loại khác biệt ngoài cột ròng.

### 3.4. Từ khóa lỗi về tầng xuất hiện sai lệch

Trước khi quy trách nhiệm, dựng các điểm kiểm độc lập. Các tên RAW, CURRENT và REPORT là lớp logic của tình huống; triển khai thực có thể khác.

| Khóa | Nguồn C18 | Đã nhận/RAW theo bằng chứng mẫu | CURRENT trước sửa | REPORT trước sửa | Bằng chứng dẫn tới kết luận |
|---|---|---|---|---|---|
| K1 | Có +120 | Có, lượt L1 | Có +120 | Có +120 | Đối chiếu cùng khóa/amount qua các tầng |
| K2 | Có −120 | Có trong lượt L2 của ca mẫu | Không có | Không có | Nhật ký RULE-OLD ghi K2 bị loại bởi điều kiện âm |
| K3 | Có +75 | Chưa có vì L3 chưa chạy | Không có | Không có | Kế hoạch L3 và trạng thái dừng, không có attempt hoàn tất |
| K4 | Có +45 | Chưa có vì L3 chưa chạy | Không có | Không có | Cùng phạm vi L3; không suy “đọc được 0 dòng” |

Trong nhánh mẫu này, K2 chứng minh lỗi ở ranh giới biến đổi/áp dụng sau khi đã nhận, còn K3/K4 chứng minh đoạn đọc L3 chưa thực hiện. Nếu một hệ thống thật không giữ RAW hoặc log không có row-level rejection, không tự điền cột “đã nhận” bằng suy đoán. Ghi UNKNOWN tại ranh giới đó, thu bằng chứng được phép hoặc thiết kế phép thử tái hiện; chưa kết luận duy nhất extractor hay filter.

Một số log chỉ có tổng count hoặc số bản tin kỹ thuật, không có từng khóa. Có thể dùng chúng để định vị lượt liên quan, nhưng bằng chứng khớp khóa cần lấy từ nguồn/đích hoặc lớp lưu đã được duyệt. Không khẳng định mọi consumer SAP cung cấp cùng loại row log hoặc cùng ý nghĩa count.

### 3.5. Sơ đồ truy vết có cổng dừng

```mermaid
flowchart TD
    A["Chốt contract và chuẩn nguồn C18"] --> B["Chốt phiên đích và danh tính"]
    B --> C{"Cùng biên, tiền và hạt?"}
    C -->|"Chưa rõ"| H["HOLD: bổ sung bằng chứng"]
    C -->|"Có"| D["So công ty, count và tổng dấu"]
    D --> E["Kiểm khóa rỗng và khóa trùng"]
    E --> F{"Khóa hợp lệ, mỗi phía một dòng?"}
    F -->|"Không"| I["FAIL: giữ chi tiết dòng lỗi"]
    F -->|"Có"| G["So hai phía theo đủ khóa"]
    G --> J["Tách thiếu, thừa và sai field"]
    J --> K["Lần về tầng đầu tiên lệch và run/rule"]
    K --> L["Sửa được duyệt và retest cùng biên"]
    L --> M["Kiểm replay, quyền và điều kiện công bố"]
```

### 3.6. Năm quyết định thiết kế và lý do

1. **Chốt C18 trước khi lấy chi tiết.** Nếu nguồn thay đổi giữa phép tổng hợp và phép đọc dòng, cầu nối không còn bảo toàn. Giữ evidence/snapshot hoặc cơ chế nhất quán được nguồn hỗ trợ; giờ truy vấn đơn thuần không tái tạo lịch sử.
2. **Dùng khóa đầy đủ và so hai phía.** INNER JOIN chỉ thấy K1, che ba khóa thiếu. LEFT JOIN từ nguồn phát hiện thiếu nhưng không đủ để tìm dòng chỉ có ở đích. So hai phía còn bắt lỗi sai công ty biến thành một khóa thiếu và một khóa thừa.
3. **Chặn khóa trùng trước khi ghép chi tiết.** Một khóa có hai bản ở mỗi bên có thể tạo bốn tổ hợp join. Phải phân biệt log giao nhận nhiều lần với bảng hiện trạng có đúng một dòng, không SUM rồi giả rằng nguồn đã duy nhất.
4. **Giữ delta cùng phân loại và field gốc.** Delta của dòng thiếu âm là +120, nhưng loại lỗi vẫn MISSING_TARGET. Việc giữ amount nguồn/đích và present flag tránh sửa nhầm bằng cách bỏ số dương.
5. **Tách quyền điều tra và quyền người xem.** Người được phép đối soát A+B có thể tìm lỗi bù trừ; U-A chỉ nghiệm thu phần A. Không cấp thêm quyền B chỉ để U-A thấy được toàn bộ cầu nối.

### 3.7. Hồ sơ đầu-cuối và nhánh retest

Gói bàn giao logic mang mã `TRACE-DT06-C18-V1`. Mã này là thiết kế học tập, không phải workflow hoặc object SAP chuẩn. Gói giữ hợp đồng, chuẩn bốn khóa, phiên đích trước/sau, bảng diff, log L1–L3 và quy tắc cũ/mới, mapping nguồn–đích, kết quả quyền và quyết định ký.

| Cổng | Given và When | Then bắt buộc | Quan sát giả lập và quyết định |
|---|---|---|---|
| G1: cùng căn cứ | Contract DT-06, C18, VND/triệu, 0L; chốt chuẩn và phiên đích | Đủ bằng chứng cùng phạm vi/biên hoặc HOLD | Chuẩn bốn khóa và TARGET_BEFORE chỉ K1; so hợp lệ, đích FAIL completeness |
| G2: tổng và nhóm | So toàn bộ rồi theo công ty | Toàn bộ delta0 không che A+120/B−120 | Đúng bảng mục 3.2; không ký bằng net0 |
| G3: khóa | Kiểm unique rồi so hai phía | K1 match; K2/K3/K4 thiếu; không khóa thừa | Ba khóa lỗi, đóng góp +120/−75/−45; PASS phép chẩn đoán |
| G4: nguyên nhân | Nối khóa với ranh giới nhận–áp dụng và log | K2 do filter âm; K3/K4 do lượt chưa thực hiện trong mẫu | RULE-OLD/L2 và kế hoạch L3 giải thích hai nhóm lỗi; giữ log cũ |
| G5: sửa L2 riêng | Sửa điều kiện loại âm và áp đúng K2 theo thủ tục hỗ trợ | Hai khóa A, A0; toàn bộ lúc này0 vì B còn thiếu | Quan sát K1/K2, net0; PASS sửa L2 nhưng HOLD công bố C18 |
| G6: hoàn tất L3 | Khôi phục L3 và đối chiếu lại cùng C18 | K1–K4 đúng amount, bốn dòng/bốn khóa; A0/B120 | Quan sát dương240/âm−120/net120; PASS fixture sau sửa |
| G7: replay | Giao nhận lại cùng dữ liệu bằng semantics hiện trạng đã chọn | Current vẫn bốn khóa, field không đổi | Không thêm bản K3/K4; PASS replay của phạm vi đã thử |
| G8: tiêu thụ/quyền | Mở tổng, chi tiết, export theo U-A/U-B/U-AB/U-0 | Đúng bảng quyền mục 6, không lọt khóa/tổng ngoài quyền | Chỉ điền actual sau thử đường tiêu thụ thực; runtime hiện NOT_TESTED |

**Ngoại lệ gián đoạn giữa L3:** sau G5, L3 mới commit K3 rồi lỗi, current có K1/K2/K3, A0/B75, ba khóa. Nếu lần tiếp tục append cả K3 và K4, kết quả thành năm dòng vật lý/bốn khóa, B195 và net195. Giữ attempt lỗi, xác minh durable state rồi tiếp tục theo cơ chế của đúng tuyến. Retest đạt khi current chỉ K1–K4, K3=75/K4=45 một lần mỗi khóa; không sửa log timeout thành thành công và không xóa tùy tiện một dòng để giả chứng minh cơ chế replay đúng.

**Kết luận mẫu:** phép tính và thiết kế truy vết của TRACE-DT06-C18-V1 đạt trên fixture sau G6/G7. Người phụ trách nghiệp vụ xác nhận measure và số công ty; phát triển xác nhận hạt/khóa, quy ước bản đảo và mapping; phân tích giữ diff/bằng chứng; vận hành giữ attempt, điểm dừng, nạp bù, lịch kế tiếp và mốc công bố. Hỗ trợ nguồn thật, continuity, hiệu năng và quyền runtime vẫn NOT_TESTED cho tới khi có actual đúng quyền. Không công bố chỉ vì đã tính được oracle của bài.

## 4. So hai phía bằng SQL chỉ đọc

Các đoạn SQL minh họa logic trên SAP HANA SQL. Tên object tự đặt không phải CDS/API chuẩn, không trực tiếp đọc hay sửa hệ thống SAP. Người triển khai phải kiểm cú pháp và quyền theo môi trường, dùng lát dữ liệu hữu hạn đã được duyệt và tránh truy vấn rộng gây tải nguồn. Bài không thực hiện SAP runtime.

### 4.1. Kiểm điều kiện đầu vào trước khi FULL OUTER JOIN

Trên hai tập evidence đã chốt cùng biên, kiểm ít nhất:

```sql
-- SOURCE_EVIDENCE_C18 là tên logic của bản chứng cứ được duyệt.
-- Chạy tương tự cho TARGET_CANDIDATE; không phải lệnh tạo bảng.
SELECT SourceSystem, CompanyCode, FiscalYear,
       AccountingDocument, LineItem, COUNT(*) AS PhysicalRows
FROM SOURCE_EVIDENCE_C18
GROUP BY SourceSystem, CompanyCode, FiscalYear,
         AccountingDocument, LineItem
HAVING COUNT(*) <> 1;
```

Kết quả mong đợi cho chuẩn DT-06 là không có dòng. Kiểm riêng null/blank của từng thành phần khóa trước đó; một nhóm khóa NULL cũng không trở thành hợp lệ chỉ vì count bằng 1. Kiểm amount, currency, đơn vị và field bắt buộc theo contract. `COUNT(Amount)` không đếm amount NULL, còn `COUNT(*)` đếm dòng; vì vậy hai số có thể khác nhau. Không dùng `COALESCE(Amount,0)` để làm mất dấu hiệu thiếu amount.

Nếu phát hiện duplicate, dừng kết luận một-dòng-mỗi-khóa. Giữ bản vật lý, attempt/version và semantics để tìm nguyên nhân. `SELECT DISTINCT` hoặc `SUM(DISTINCT Amount)` không phải phép sửa chung: hai chứng từ hợp lệ có thể cùng amount, và một key có hai bản khác nhau có thể không phải bản trùng có thể bỏ.

### 4.2. Ví dụ tự chứa trả đúng ba khóa thiếu

Đoạn sau dựng toàn bộ dữ liệu ngay trong câu SELECT bằng CTE và DUMMY, không CREATE/INSERT/UPDATE/DELETE. Các dòng đã được biết là duy nhất, amount không-null và cùng triệu VND. Chỉ trong điều kiện đã kiểm ấy, amount của phía vắng mặt được tính bằng 0 trong cầu nối.

```sql
WITH S AS (
  SELECT 'S1' AS SourceSystem, 'A' AS CompanyCode,
         2026 AS FiscalYear, '61001' AS AccountingDocument,
         '10' AS LineItem, 'VND' AS Currency,
         CAST(120 AS DECIMAL(18,2)) AS AmountMillion,
         CAST('INV-A' AS NVARCHAR(40)) AS ReferenceText,
         1 AS PresentFlag
  FROM DUMMY
  UNION ALL
  SELECT 'S1','A',2026,'61002','10','VND',-120,
         'Đảo INV-A',1 FROM DUMMY
  UNION ALL
  SELECT 'S1','B',2026,'62001','10','VND',75,
         'INV-B',1 FROM DUMMY
  UNION ALL
  SELECT 'S1','B',2026,'62002','10','VND',45,
         'INV-B2',1 FROM DUMMY
), T AS (
  SELECT * FROM S WHERE AccountingDocument = '61001'
)
SELECT
  COALESCE(S.SourceSystem,T.SourceSystem) AS SourceSystem,
  COALESCE(S.CompanyCode,T.CompanyCode) AS CompanyCode,
  COALESCE(S.FiscalYear,T.FiscalYear) AS FiscalYear,
  COALESCE(S.AccountingDocument,T.AccountingDocument)
    AS AccountingDocument,
  COALESCE(S.LineItem,T.LineItem) AS LineItem,
  S.PresentFlag AS SourcePresent,
  T.PresentFlag AS TargetPresent,
  S.Currency AS SourceCurrency,
  T.Currency AS TargetCurrency,
  S.AmountMillion AS SourceAmountMillion,
  T.AmountMillion AS TargetAmountMillion,
  S.ReferenceText AS SourceReference,
  T.ReferenceText AS TargetReference,
  CASE
    WHEN S.PresentFlag IS NULL THEN 'EXTRA_TARGET'
    WHEN T.PresentFlag IS NULL THEN 'MISSING_TARGET'
    WHEN S.Currency <> T.Currency THEN 'CURRENCY_DIFF'
    WHEN S.AmountMillion <> T.AmountMillion THEN 'AMOUNT_DIFF'
    WHEN S.ReferenceText <> T.ReferenceText THEN 'REFERENCE_DIFF'
    ELSE 'MATCH'
  END AS FirstDifference,
  CASE
    WHEN S.PresentFlag IS NULL THEN T.AmountMillion
    WHEN T.PresentFlag IS NULL THEN -S.AmountMillion
    WHEN S.Currency <> T.Currency THEN NULL
    ELSE T.AmountMillion - S.AmountMillion
  END AS DeltaMillion
FROM S
FULL OUTER JOIN T
  ON S.SourceSystem = T.SourceSystem
 AND S.CompanyCode = T.CompanyCode
 AND S.FiscalYear = T.FiscalYear
 AND S.AccountingDocument = T.AccountingDocument
 AND S.LineItem = T.LineItem
ORDER BY CompanyCode, AccountingDocument, LineItem;
```

Kết quả gồm bốn hàng như mục 3.3, không chỉ những hàng khác nhau. Giữ hàng MATCH khi cần làm tổng kiểm tra; báo cáo lỗi có thể trình bày riêng ba hàng còn lại nhưng không được quên count tổng tập.

`FirstDifference` chỉ là nhãn ưu tiên hiển thị. Khi áp dụng lên dữ liệu thật, ghi cờ riêng cho từng field để không che hai lỗi cùng khóa, ví dụ vừa sai amount vừa sai reference. Phải bổ sung so sánh null-safe theo tính bắt buộc của field: hai NULL không tự có nghĩa là dữ liệu nghiệp vụ đã hợp lệ. Sai currency/đơn vị phải chặn phép trừ tiền; không cộng các delta khác mã tiền thành một số chung.

### 4.3. Tổng hợp bảng diff mà không mất lỗi triệt tiêu

Đối chiếu hai lượng khác nhau:

```text
SUM(DeltaMillion)                 = 0
COUNT(các khóa có khác biệt)       = 3
SUM(ABS(DeltaMillion))             = 240 triệu VND
```

Tổng trị tuyệt đối 240 là **thước đo chẩn đoán chênh lệch**, không phải doanh thu mới, tổn thất tài chính hay số cần hạch toán. Với lỗi reference nhưng amount vẫn đúng, delta tiền có thể bằng 0 mà key vẫn phải được tính vào số khóa sai field. Vì vậy không thay “số khóa lỗi” bằng count những delta tiền khác 0.

Khi gom lại theo công ty, giữ tối thiểu source count, target count, distinct key count, missing/extra/duplicate/field-diff count, tổng dương, tổng âm và net theo currency. Không chỉ giữ một cột net delta. Nếu nhóm chỉ tồn tại ở một bên, full set của nhóm vẫn phải xuất hiện trong báo cáo đối chiếu.

### 4.4. Không nối thẳng hai tập đang có nhiều bản trên một khóa

Giả sử một log có K3 hai lần do retry; current có K3 một lần. Log count2 không tự chứng minh current bị nhân. Chọn đúng sản phẩm so sánh:

- **Current với current:** mỗi phía cần biểu diễn một trạng thái hợp lệ trên khóa; kiểm version và quy tắc chọn trạng thái.
- **Log với log:** cần khóa giao nhận/sự kiện, semantics before/after/delta và thứ tự, không chỉ khóa nghiệp vụ.
- **Snapshot với snapshot:** cần cùng hạt, biên và phạm vi, không cộng hai generation như hai khoản doanh thu.

Không áp “lấy bản mới nhất theo thời gian tải” nếu không có thẩm quyền thứ tự từ nguồn; một ảnh cũ đến muộn có thể ghi đè ảnh đúng. Bài này không thiết kế lại thuật toán delta. Nó yêu cầu người điều tra chỉ dùng tập hiện trạng đã được chứng minh đúng contract trước khi so một-dòng-mỗi-khóa.

## 5. Lần từ báo cáo về SAP theo đúng tầng bằng chứng

### 5.1. Bắt đầu ở giao diện người dùng nhưng không dừng ở ảnh chụp

Ghi tên báo cáo/query/model, measure, bộ lọc có hiệu lực, người dùng, tiền tệ, đơn vị hiển thị, đường đọc live/import nếu có và phiên dữ liệu. Một ảnh chụp “A=120” thiếu ngữ cảnh không đủ tái hiện.

Tại cùng phiên, chọn công ty A rồi đi tới danh sách đóng góp. Danh sách phải giải thích tổng theo đúng measure; không lấy một ứng dụng chi tiết có định nghĩa khác rồi cộng tùy ý. Nếu danh sách phân trang/Top N, kiểm cách lấy tập đầy đủ đã được duyệt; không coi trang đầu là toàn bộ evidence. Giữ nguyên khóa khi xuất tệp, gồm các số 0 đầu.

### 5.2. Dùng lineage để xác định object và phép biến đổi cần xem

Trong SAP Datasphere, Impact and Lineage Analysis hỗ trợ quan sát nguồn/phụ thuộc và các phép biến đổi ở mức object; chế độ hiển thị và quyền ảnh hưởng những gì có thể thấy. Đây là công cụ định vị, **không phải** bằng chứng row K2 đã đi qua một lượt chạy cụ thể.

Với từng object trên đường của report, nối thêm bằng chứng có version:

```text
Story/query/phiên tiêu thụ
→ model/view được tiêu thụ
→ quy tắc tổng hợp, filter, join và mapping
→ bảng hiện trạng/phiên đích
→ run/object/attempt của lượt nạp
→ nguồn đã được phép dùng và evidence C18
→ khóa chứng từ
```

Nếu lineage không hiện một object do quyền hoặc không có metadata liên kết, ghi giới hạn ấy và phối hợp người có quyền theo quy trình. Không tăng quyền hoặc lấy raw ngoài phạm vi chỉ để vẽ được sơ đồ đầy đủ.

### 5.3. So khóa ở từng ranh giới, tìm điểm lệch đầu tiên

| Quan sát | Giả thuyết cần kiểm | Bằng chứng để phân biệt |
|---|---|---|
| Nguồn có K2, landing không có | Chưa đọc, filter nguồn, quyền hoặc tuyến thiếu thay đổi | Scope/run và bằng chứng đọc đúng khóa, không chỉ giờ job |
| Landing có K2, current không có | Filter, mapping, bị từ chối hoặc áp dụng sai | Rule version, trạng thái xử lý, key trace trước/sau biến đổi |
| Current có K2, model không có | Join làm mất, điều kiện âm, điều kiện kỳ/quyền | Kết quả từng phép biến đổi cùng phiên, cardinality và filter hiệu lực |
| Model có K2, báo cáo không có | Bộ lọc tiêu thụ, phiên import, công thức hoặc quyền | Request/context, phiên mô hình, danh tính và danh sách đóng góp |
| Đủ key nhưng amount khác | Scale, dấu, mapping hoặc measure khác | Giá trị gốc, amount/currency, công thức và field diff theo khóa |
| Amount đúng nhưng thuộc tính khác | Master/reference/nhóm chưa bắt kịp hoặc ghép sai | Contract thuộc tính tại thời điểm nào và bằng chứng đổi field |

Đây là danh sách giả thuyết, không phải kết luận tự động theo triệu chứng. Cùng một biểu hiện có thể đến từ nhiều nguyên nhân; một lỗi quyền không được “sửa” bằng cách bỏ điều kiện dữ liệu nghiệp vụ.

### 5.4. Nối lỗi vào lượt nạp và khả năng thật của công cụ

SAP Datasphere Data Integration Monitor/Flows và Task Logs có thể cung cấp định danh object, lần chạy, trạng thái, thời gian và thông điệp theo loại tác vụ/quyền. Dùng chúng để giữ quan sát của đúng lượt. Khả năng tải run details hoặc loại thông tin chi tiết phụ thuộc công cụ và trường hợp; không coi một file log tải xuống là tự đủ toàn bộ khóa nghiệp vụ.

Riêng cột `Records` trong Task Logs mô tả số bản ghi của bảng đích sau tác vụ với những loại object/activity được hỗ trợ, không mặc định là số đọc hoặc số nạp mới của lượt đó. Nếu sau L2 current vẫn một dòng, `Records=1` không chứng minh L2 nạp thêm một dòng hay không nhận K2. Tách số dòng nhận, bị loại và áp dụng từ bằng chứng đúng ranh giới; thiếu bằng chứng thì ghi UNKNOWN.

Phải phân biệt:

- Thời điểm tác vụ chạy với biên dữ liệu nguồn.
- Dữ liệu đã nhận với dữ liệu đã áp dụng bền vững.
- Một task hoàn tất kỹ thuật với một phiên đã đối soát và công bố.
- Count bản tin kỹ thuật với count dòng hiện trạng.
- Một flow đang hoạt động theo cấu hình của nó với bằng chứng đã bắt kịp biên C18.

Không thay trạng thái của lượt cũ để che lỗi L2. Lượt sửa cần nối về lỗi và giữ rule mới, scope, actual, checkpoint/biên phù hợp tuyến và người xác nhận. Việc chạy bù thật cần theo thủ tục được hỗ trợ của nguồn/consumer; bài không đưa lệnh reset queue, xóa subscription hay sửa bút toán.

### 5.5. Truy về chứng từ mà không khẳng định nhầm khả năng nguồn

Trong ứng dụng SAP phù hợp, người có quyền kiểm lại mã công ty, năm, số chứng từ và dòng, trạng thái, ngày hạch toán, amount/currency và tham chiếu bản đảo. Giữ cả gốc K1 và đảo K2 theo chỉ tiêu của DT-06. Tham chiếu hóa đơn giúp giải thích nghiệp vụ nhưng không thay primary key; nhiều dòng có thể cùng tham chiếu.

Tài liệu Accounting Document value help minh họa vai trò mã công ty, năm và số chứng từ. Nó không phải lời khuyên dùng value help làm nguồn extraction cho báo cáo này. Đối tượng dòng thực tế, khóa, ngữ nghĩa amount và capability phải được xác minh ở edition/release đang triển khai.

## 6. Quyền, ca sai lệch độc lập và hồ sơ ký

### 6.1. Oracle phải theo danh tính đang thử

| Danh tính | Tập được phép ở C18 sau sửa | Dòng/khóa | Net triệu VND | Điều không được suy |
|---|---|---:|---:|---|
| U-A | K1, K2 | 2/2 | 0 | Net0 không phải không có dữ liệu |
| U-B | K3, K4 | 2/2 | 120 | Net120 không có nghĩa được xem A |
| U-AB | K1–K4 | 4/4 | 120 | Kết quả rộng quyền không ký thay U-A/U-B |
| U-0 | Không được xem chi tiết hoặc tổng hợp | Không cung cấp dữ liệu trái quyền | Không công bố tổng | Lỗi mạng không phải bằng chứng deny đúng |

Trước sửa, U-B chưa có dòng tại đích; đó là thiếu dữ liệu so với chuẩn B hai dòng. Sau sửa, U-A có hai dòng bù trừ; đó là trạng thái hợp lệ. Không dùng cùng nhãn “không phát sinh” cho hai tình huống.

Data access control của Datasphere phải được kiểm theo đường tiêu thụ và ranh giới enforcement của thiết kế; quyền mô hình hóa hoặc preview trong space có thể rộng hơn quyền người tiêu thụ. Không coi việc modeler đọc được RAW là bằng chứng U-B được phép đọc RAW. Thử tổng, drill-down, bộ lọc, export và các đường consumption thực tế được duyệt, không mô phỏng U-B chỉ bằng filter B trên phiên quản trị.

Chỉ chia sẻ khóa/diff/log cho người được phép đọc phạm vi tương ứng. Che token, credential, dữ liệu cá nhân và thông tin không cần thiết. Có thể bàn giao định danh evidence thay nội dung raw rộng quyền; file log chưa rà soát không phải tài liệu mặc định gửi cho mọi người.

### 6.2. Các biến thể độc lập phải phát hiện được

Mỗi hàng dưới đây bắt đầu lại từ chuẩn bốn dòng DT-06; không cộng chúng thành một tổng lỗi chung.

| Ca | Thay đổi ở đích | Net toàn bộ | Tín hiệu bắt lỗi chính |
|---|---|---:|---|
| E1 | Chỉ K1 như trước sửa | 120 | Thiếu K2/K3/K4; A+120/B−120 |
| E2 | Chỉ K3/K4, mất cả cặp A | 120 | Hai khóa thay bốn, A thiếu hai dòng dù net công ty A vẫn0 |
| E3 | Đủ bốn dòng nhưng nhân thêm K1/K2 | 120 | Sáu dòng/bốn khóa, dương360/âm−240 |
| E4 | Đủ khóa nhưng K3=85, K4=35 | 120 | Hai field diff +10/−10; count, công ty, tổng dấu đều có thể khớp |
| E5 | Chuyển nhầm công ty của K2 sang B, amount−120 giữ nguyên | 120 | Thiếu key A/61002, thừa key B/61002; A120/B0 |
| E6 | K2 đúng key/amount nhưng tham chiếu đảo sai | 120 | Field diff reference; không cần có delta tiền |
| E7 | Giao lại L3 bằng append vào trạng thái đã đủ | 240 | Sáu dòng/bốn khóa, B240; raw giao lại khác current bị nhân |
| E8 | K2 amount NULL thay vì−120 | Không xác nhận đầy đủ | Count amount khác count dòng; không lấp0 rồi ký |

Riêng E5 không được nói “đủ đúng khóa nhưng sai công ty”: công ty là thành phần khóa, nên đó là một khóa thiếu và một khóa thừa. Field comparison sau khi join theo đủ khóa sẽ không ghép hai dòng đó thành một.

### 6.3. Bộ ca nghiệm thu có kết quả cụ thể

| Mã | Điều kiện/thao tác | Kết quả cần giữ |
|---|---|---|
| T01 | So SOURCE_C18 với TARGET_BEFORE | Nguồn4/đích1; delta công ty +120/−120, net0 |
| T02 | So hai phía theo năm thành phần khóa | Missing K2/K3/K4, extra0, K1 match |
| T03 | Tính cầu nối theo key | +120−75−45=0; số khóa lỗi3 |
| T04 | Chỉ dùng INNER JOIN ở ca E1 | Chỉ thấy K1; phép thử chứng minh cách đó không đủ completeness |
| T05 | Có bản ghi source key bị null/blank | Chặn so một-dòng-mỗi-khóa, giữ field lỗi, không gán key giả |
| T06 | Ca E3 nhân cặp triệt tiêu | Physical6/distinct4, dương360/âm−240; FAIL dù nhóm/net đúng |
| T07 | Ca E4 sai amount bù trừ | K3 delta+10, K4 delta−10; hai lỗi field, FAIL |
| T08 | Ca E5 sai công ty | Missing S1/A/2026/61002/10; extra S1/B/2026/61002/10 |
| T09 | Ca E6 sai reference | FAIL field dù delta tiền0 và count4 |
| T10 | Ca E8 amount NULL | Chưa có tổng đầy đủ; không giả NULL=0 |
| T11 | K2 có ở landing nhưng bị RULE-OLD loại | Gắn key với L2/rule và ranh giới lệch, không quy lỗi đọc nguồn |
| T12 | L3 chưa có attempt chạy | Ghi chưa thực hiện/thiếu dữ liệu, không ghi actual đọc0 |
| T13 | Sửa L2 riêng | Hai key A, net0 toàn bộ; HOLD C18 vì thiếu B |
| T14 | Khôi phục L3 đủ | Bốn key, A0/B120, dương240/âm−120/net120 |
| T15 | L3 dừng sau K3, rồi tiếp tục | Từ3 key/net75 về4 key/net120; không5 dòng/net195 |
| T16 | Replay sau hoàn tất | Current vẫn4 dòng/4 key, từng amount và reference không đổi |
| T17 | U-A/U-B mở/export C18 | Hai key A/net0 hoặc hai key B/net120; không khóa ngoài quyền |
| T18 | U-0 thử đường consumption | Không lộ chi tiết/tổng; phân biệt deny với lỗi kỹ thuật |
| T19 | So nguồn đã sang biên mới với đích C18 | Không kết luận mất dữ liệu tại C18 chỉ từ tổng hiện tại; căn chỉnh lại |
| T20 | Mở lại evidence trước sửa sau khi đã sửa | TARGET_BEFORE vẫn1 key/net120; phiên sau riêng, giữ quan sát lỗi |

### 6.4. Phân biệt trạng thái kết luận

- **PASS phép tính/fixture:** số kỳ vọng và logic kiểm chứng của bộ dữ liệu học tập nhất quán.
- **FAIL:** đã biết hai phía cùng contract nhưng có khóa/field/cổng không đạt.
- **HOLD:** chưa đủ bằng chứng để căn chỉnh hoặc chốt nguyên nhân/điều kiện công bố; nêu chính xác dữ kiện còn thiếu.
- **NOT_TESTED:** chưa thực hiện phần runtime tương ứng, không được điền PASS theo mong muốn.

Một ca ngoại lệ có thể PASS hành vi chặn công bố trong khi tập dữ liệu ấy vẫn FAIL completeness. “Đã phát hiện đúng lỗi” không biến dữ liệu sai thành dữ liệu được phát hành. Khi retest, giữ quan sát ban đầu và phiên sửa, không chỉ đổi nhãn đỏ sang xanh.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong truy vết | Cách sửa có bằng chứng |
|---|---|---|
| Chỉ so net toàn bộ | E1 bỏ qua A+120/B−120 | Giữ nhóm công ty, count, tổng dấu và diff theo khóa |
| Dừng khi net từng công ty khớp | E2 mất cả cặp A vẫn A0/B120 | So tập khóa và count theo công ty |
| Chỉ dùng INNER JOIN | Dòng thiếu biến mất khỏi kết quả | So hai phía sau kiểm unique/key hợp lệ |
| Ghép theo số chứng từ đơn lẻ | Nhầm hệ, công ty hoặc năm | Dùng khóa theo hạt nguồn đã xác minh, giữ mã dạng phù hợp |
| Gom duplicate trước rồi coi như đã sửa | E3 bị che, mất dấu replay sai | Giữ physical/count theo key, tìm semantics và retest current |
| Dùng SUM(DISTINCT amount) | Loại hai giao dịch hợp lệ cùng giá trị | Đối chiếu khóa thay vì khử trùng theo tiền |
| Coi thiếu âm là thừa dương | Sửa nhầm bằng loại K1 hoặc đảo dấu thêm | Giữ presence flag, amount nguồn/đích và MISSING_TARGET |
| Biến NULL thành0 | Che lỗi E8 và tạo tổng chưa đầy đủ | Kiểm field bắt buộc, tách lỗi chất lượng trước SUM |
| Trộn scale hoặc currency | Delta không có ý nghĩa | Chốt amount–currency–scale và chặn phép trừ không tương thích |
| Lấy giờ chạy làm biên nguồn | So hai trạng thái không đồng nhất | Evidence cùng biên và manifest phiên đích rõ ràng |
| Có lineage là coi đã có root cause | Đồ thị object không chứng minh K2 đã nhận | Bổ sung key trace, run/rule/version ở ranh giới |
| Task thành công là dữ liệu đúng | Filter âm có thể chạy thành công | Giữ nghiệm thu dữ liệu độc lập trạng thái kỹ thuật |
| Dùng admin ký quyền người xem | Không bắt lộ khóa hoặc tổng ngoài quyền | Thử đúng danh tính/đường tiêu thụ đã duyệt |
| Sửa số đích hoặc xóa log để ép khớp | Không chứng minh nguồn lỗi đã được khắc phục | Sửa nguyên nhân có phê duyệt, giữ before/after và replay retest |

## Bài thực hành

Các bài dưới đây độc lập; dùng đúng bốn dòng và đơn vị triệu VND của DT-06. Không cộng ca sai của bài này vào ca sai của bài khác.

### Bài 1. Giải thích delta bằng không

Nguồn C18 có K1–K4. Đích chỉ có K1. Tính delta theo công ty và đóng góp của từng key thiếu. Nêu ít nhất ba số kiểm soát khác net chứng minh đích chưa đủ; viết một kết luận ngắn để chặn công bố.

### Bài 2. Hai báo cáo đều net120 và A0/B120

X chỉ có K3/K4. Y có đủ K1–K4 nhưng thêm một bản K1 và một bản K2. Tính physical count, distinct count, tổng dương/âm của từng báo cáo. Công ty A=0 trong X và Y có cùng ý nghĩa không? Cổng nào phải FAIL?

### Bài 3. Count và tổng dấu đều đúng

Z có đúng bốn key nhưng K3=85 và K4=35; những field khác đúng. Tính delta theo key và công ty. Vì sao count, net, tổng dương/âm không phát hiện? Nêu quan sát và retest cụ thể thay vì đề nghị sửa trực tiếp số trên dashboard.

### Bài 4. Dòng âm xuất hiện ở công ty khác

Một phiên có K1=+120 của A, dòng S1/B/2026/61002/10=−120, K3=75 và K4=45. Tính net công ty và hai tập missing/extra so với C18. Có được gọi đây là một cặp key match nhưng sai CompanyCode không? Trình bày cách lần lỗi qua mapping.

### Bài 5. RAW có dòng nhưng báo cáo thiếu

Bằng chứng được phép đọc cho thấy K2 có trong RAW/L2, bị RULE-OLD loại; L3 chưa chạy. Đội đề nghị chạy lại toàn bộ source rồi bỏ hóa đơn K1 để net bằng nguồn. Hãy chỉ ra sai ở đâu, nêu kế hoạch sửa L2/L3, trạng thái trung gian và một ca retry lỗi giữa L3 cần thử.

### Bài 6. Bàn giao điều tra và thử quyền

Sau sửa, current có bốn key đúng. U-B mở export và nhận bốn dòng/net120; U-A nhận hai dòng A/net0; U-0 gặp lỗi mạng. Đã đủ ký quyền chưa? Viết oracle cho từng người và danh sách evidence ngắn cần có trong TRACE-DT06-C18-V1, phân biệt phần fixture đã tính với runtime chưa thử.

## Câu hỏi tự kiểm tra

1. Vì sao `Delta=0` không thay cho số khóa lỗi bằng0?
2. Với dòng nguồn−120 vắng ở đích, delta+120 đang nói về điều gì?
3. Vì sao phải xử lý duplicate/null key trước khi ghép hai tập chi tiết?
4. FULL OUTER JOIN có tự chứng minh hai tập thuộc cùng biên dữ liệu không?
5. Lineage object và key-level trace khác nhau ở điểm nào?
6. Khi nào một khác biệt amount phải ghi chưa so được thay vì tính delta tiền?
7. Nguồn có K2, báo cáo không có K2 đã đủ kết luận extractor lỗi chưa?
8. PASS replay trên fixture và PASS quyền runtime khác nhau thế nào?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** A `120−0=+120`; B `0−120=−120`; toàn bộ0. K2 thiếu đóng góp+120, K3−75, K4−45. Nguồn4 dòng/4 key so với đích1/1; dương240 so120; âm−120 so0; ba key thiếu. Kết luận: “So cùng C18 và contract DT-06, net120 khớp nhưng đích thiếu K2/K3/K4 và sai số theo công ty; FAIL completeness, chưa công bố. Cần giữ evidence/rule/run và khôi phục đúng các dòng rồi retest.”

**Bài 2.** X: physical2/distinct2, dương120/âm0, net120; A không có dòng tại đích dù nguồn A có hai dòng bù trừ. Y: physical6/distinct4, dương360/âm−240, net120; A có bốn dòng vật lý do trùng cặp. X FAIL missing K1/K2; Y FAIL uniqueness của current dù đủ tập key và net công ty khớp. Không được gọi cả hai là “A không phát sinh”.

**Bài 3.** K3 `85−75=+10`, K4 `35−45=−10`; A delta0, B delta0, toàn bộ0. Z vẫn bốn dòng/bốn key, dương240, âm−120. Cần so amount theo từng key dưới cùng currency/scale. Giữ Z và mapping/run của nó, xác định ranh giới bắt đầu đổi75/45 thành85/35, sửa tầng gây lỗi rồi nạp lại theo thủ tục. Retest: đủ K1–K4, K3=75/K4=45, không field-diff, count4, dương240/âm−120 và replay không đổi. Không chỉ đổi hai ô hiển thị rồi ký pipeline.

**Bài 4.** A120; B `−120+75+45=0`; tổng120. Missing `(S1,A,2026,61002,10)`; extra `(S1,B,2026,61002,10)`. Không có key match của K2 vì công ty nằm trong khóa. Lần từ extra/missing về input/output mapping CompanyCode theo cùng run, kiểm vị trí đầu tiên A thànhB, giữ khóa và amount trước/sau, sửa mapping tại nguyên nhân rồi retest về A0/B120. Không tự gán toàn bộ chứng từ61002 vào A nếu chưa đối chiếu nguồn có thẩm quyền.

**Bài 5.** Chạy lại không sửa filter vẫn có thể loại K2; bỏ K1 đổi định nghĩa chỉ tiêu và che lỗi. Giữ RAW/L2 cùng rule cũ; sửa điều kiện âm theo contract, áp lại K2 qua đường được hỗ trợ, kiểm A hai key/net0. Khi ấy toàn bộ0 vì B còn thiếu nên chưa công bố. Khôi phục L3 để có75/45, cuối cùng4 key/net120. Nếu lỗi sau K3, trạng thái3 key/net75; retry sai append K3/K4 cho5 dòng/4 key/net195. Retest đúng phải về4/4, B120/net120, mỗi key một bản, đủ field và log attempt cũ/mới.

**Bài 6.** Chưa đủ. U-B chỉ được K3/K4, hai dòng/net120; export bốn dòng là lộ A dù net không đổi. U-A hai dòng/net0 phù hợp oracle nhưng còn phải xác minh đường tiêu thụ và field đúng. U-0 phải không được đọc chi tiết/tổng theo quyền; lỗi mạng không chứng minh deny. Evidence gồm contract C18/đơn vị/quyền, source evidence, phiên đích, diff key/field, log/rule L1–L3, mapping, retest/replay, actual theo từng danh tính và người xác nhận. Phép tính bốn dòng là PASS fixture; runtime/support/continuity/hiệu năng và quyền chưa chạy thì NOT_TESTED, không ký thay bằng tài khoản quản trị.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Các delta trái dấu có thể triệt tiêu; lỗi reference cũng có delta tiền0. Cần count và phân loại key/field lỗi riêng.
2. Đích thiếu một dòng âm làm đích cao hơn nguồn120 trong cầu nối; không chứng minh có thêm một giao dịch dương120.
3. Duplicate có thể nhân tổ hợp join; null/blank phá nhận diện. Phải giữ chi tiết lỗi và semantics, không khử trùng theo amount hoặc tự gán key.
4. Không. FULL OUTER JOIN chỉ ghép tập đã cung cấp; contract, evidence nguồn, phiên đích và biên phải được chứng minh trước.
5. Lineage giúp nhận diện object/phụ thuộc/phép biến đổi; key trace gắn một dòng cụ thể với dữ liệu và lượt/rule thực tế ở ranh giới.
6. Khi khác currency/đơn vị/scale chưa chuẩn hóa đúng contract, amount bắt buộc thiếu hoặc chưa cùng measure/biên. Không tự trừ hay lấp0 để có số.
7. Chưa. Cần kiểm ranh giới nhận, filter/mapping/join, current, tiêu thụ và quyền. DT-06 minh họa K2 đã nhận nhưng bị filter, khác K3/K4 chưa có lượt chạy.
8. Replay fixture chứng minh hành vi trên bộ dữ liệu và semantics đã cho; quyền runtime cần đúng danh tính, đường đọc/export, phiên và actual. Một phần không tự chứng nhận phần kia.

</details>

## Checklist nghiệm thu truy vết chênh lệch

- [ ] Measure và quy tắc gốc/đảo đã được chốt, không dùng số dư thay phát sinh.
- [ ] Hai phía cùng kỳ nghiệp vụ, sổ, phạm vi và trạng thái theo contract.
- [ ] Chuẩn nguồn và phiên đích có biên/evidence rõ ràng, không so hai trạng thái tùy ý.
- [ ] Amount, mã tiền, vai trò tiền và scale tương thích trước khi tính delta.
- [ ] Hạt và toàn bộ thành phần khóa đã được xác minh theo nguồn/tuyến thật.
- [ ] Null/blank key, missing amount/currency và duplicate đã được kiểm riêng.
- [ ] Có physical count và distinct key count, không chỉ net.
- [ ] Có tổng dương/âm và nhóm công ty theo từng currency.
- [ ] So tập khóa cả hai phía, bao gồm nhóm chỉ có ở nguồn hoặc chỉ có ở đích.
- [ ] Field diff giữ amount/reference/thuộc tính cần thiết, không chỉ cột delta ưu tiên.
- [ ] Mỗi key lỗi nối được tới ranh giới dữ liệu và run/rule/version hoặc ghi rõ UNKNOWN.
- [ ] Lineage, log kỹ thuật và bằng chứng dòng không bị dùng thay thế cho nhau.
- [ ] L2 sửa riêng không được coi là đủ C18 khi L3 còn thiếu.
- [ ] Retest giữ đúng bốn key, A0/B120, dương240/âm−120/net120 của DT-06.
- [ ] Replay/gián đoạn không nhân dòng hiện trạng hoặc tự nâng checkpoint khi chưa xác minh.
- [ ] Tổng, chi tiết, filter và export được thử theo U-A/U-B/U-AB/U-0 trên đường cần nghiệm thu.
- [ ] Evidence trước sửa và quan sát thất bại được giữ cùng retest; không sửa số nguồn/đích để ép khớp.
- [ ] Kết luận phân biệt PASS fixture, FAIL/HOLD và NOT_TESTED runtime, có người xác nhận và phạm vi công bố.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ khái niệm SQL, metadata và công cụ SAP. Fixture DT-06, tên object logic, phân loại lỗi, SQL mẫu và cổng nghiệm thu là thiết kế học tập; không phải log hoặc cấu hình SAP đã được thực thi. Đối chiếu đúng edition/release và quyền khi áp dụng; một số nội dung SAP Help được kiểm chứng qua chỉ mục tài liệu chính thức khi trang động không xuất toàn văn.

1. [SAP Help — Accounting Document, I_AccountingDocumentStdVH](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/deb6481153924d84845189c6827f68a4.html): vai trò mã công ty, năm và số chứng từ trong value help; không dùng như cam kết extraction.
2. [SAP Help — Journal Entry Item Basic](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/50b1d45d70f24030a47e381dba83f009.html): ví dụ metadata dòng và measure tiền; kiểm mục đích/capability của nguồn chọn thực tế.
3. [SAP HANA SQL Reference — COUNT Function, 2.0 SPS08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?version=2.0.08): phân biệt count biểu thức không-null với count dòng/giá trị duy nhất.
4. [SAP HANA SQL Reference — SELECT Statement, 2.0 SPS07](https://help.sap.com/docs/SAP_HANA_PLATFORM/42668af650f84f9384a3337bcd373692/20fcf24075191014a89e9dc7b8408b26.html?version=2.0.07): cú pháp SELECT, join và outer join; kiểm tương thích môi trường trước khi dùng SQL mẫu.
5. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html): phân tích nguồn, tác động và phụ thuộc ở mức object.
6. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html), [bản tài liệu SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): theo dõi lần chạy, object và thông điệp theo loại flow, không thay đối soát nghiệp vụ.
7. [SAP Help — Reviewing Task Logs](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/399e52f2b3824026a2c427a346fa792d.html): lịch sử task, định danh, trạng thái/thời gian và quyền cần thiết để đọc log.
8. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html), [bản tài liệu SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): chính sách row-level, protected view và giới hạn ranh giới enforcement; thử đúng đường tiêu thụ thay vì dùng quyền modeler ký thay người xem.
