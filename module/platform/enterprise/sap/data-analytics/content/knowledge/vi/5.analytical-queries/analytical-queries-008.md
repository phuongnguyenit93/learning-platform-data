# Kiểm tra tham số ngày hiệu lực và văn bản theo thời gian

> Một báo cáo tháng 11 có thể dùng tên tổ chức tại ngày 30/11, tên tại ngày chạy hoặc tên tại ngày của từng giao dịch. Phải chốt lựa chọn đó và giá trị ngày thực sự được truyền vào query; cùng tổng tiền không chứng minh rằng thuộc tính và văn bản đã được chọn đúng thời gian.

## Mục tiêu học tập

- Phân biệt kỳ chọn fact, ngày hiệu lực của master/text, mốc dữ liệu và thời điểm thực thi query.
- Lập hợp đồng cho tham số key date, nguồn cấp giá trị, ngôn ngữ và phiên bản dữ liệu phụ thuộc thời gian.
- Tính kết quả kỳ vọng khi cùng tập chứng từ được phân nhóm theo một key date chung hoặc theo ngày của từng fact.
- Phát hiện mất fact, nhân dòng, sai nhãn và sai phân bổ do thiếu điều kiện ngôn ngữ hoặc hiệu lực.
- Thiết kế bằng chứng tái lập và ca thử quyền khi chuyển query qua CDS, BW/4HANA, Datasphere và SAC.

## 1. Năm mốc thời gian không được gộp vào một ô “Date”

Sản phẩm cần bàn giao của bài là **hồ sơ kiểm chứng cách query chọn thuộc tính và văn bản theo thời gian**. Hồ sơ phải giải thích được vì sao cùng mã đối tượng hiện thành một tên cụ thể, thuộc một nhóm cụ thể và có một giá trị tiền cụ thể trong đúng lần chạy.

| Mốc hoặc khoảng | Câu hỏi nó trả lời | Ví dụ trong hồ sơ |
|---|---|---|
| Khoảng chọn fact | Giao dịch nào thuộc chỉ tiêu? | Posting Date từ 01/11 đến hết 30/11/2026 |
| Ngày hiệu lực, key date | Thuộc tính, tên hoặc cấu trúc nào có hiệu lực để diễn giải mã? | Ngày 30/11/2026 cho master và text đã chỉ định |
| Khoảng hiệu lực của một bản master/text | Bản ghi này được áp dụng trong khoảng nào? | Valid From 16/11/2026, Valid To 31/12/9999 |
| Mốc dữ liệu và phiên bản đã biết | Fact/master nào đã sẵn có trong bản đối chiếu? | Fact F0 và master M1 đã chốt lúc 08:00 ngày 02/12/2026 |
| Thời điểm thực thi | Người dùng thực sự chạy request lúc nào? | Run R0 lúc 08:05 ngày 02/12/2026 |

Ngày trên chứng từ còn có thể là Document Date, ngày tạo hoặc ngày thay đổi. Chúng không thay thế nhau chỉ vì cùng kiểu `Date`. Một fact có Posting Date tháng 11 nhưng đến kho ngày 08/12 vẫn thuộc tháng 11 theo định nghĩa đã chọn; nó không thuộc **bản dữ liệu F0** nếu F0 đã chốt trước khi nhận fact đó.

Đặt câu hỏi rõ hơn câu “xem doanh thu tháng trước”:

- Lấy doanh thu đã ghi sổ tháng 11, trình bày theo cơ cấu ngày 30/11?
- Lấy cùng doanh thu tháng 11 nhưng tái trình bày theo cơ cấu hiện hành ngày 05/12?
- Gán từng dòng doanh thu cho cơ cấu có hiệu lực tại Posting Date của chính dòng đó?
- Tái lập đúng báo cáo đã công bố ngày 02/12, bao gồm cả phiên bản text lúc công bố?

Đây là bốn hợp đồng khác nhau. Không có một lựa chọn đúng chung cho mọi chỉ tiêu. Chủ chỉ tiêu phải chọn, rồi nhóm dữ liệu chứng minh query thực hiện đúng lựa chọn đó.

## 2. Key date có ý nghĩa trong đúng mô hình và runtime

Trong tài liệu analytical CDS của SAP, time-dependent text và master data được xử lý bằng ngữ nghĩa tương ứng trong mô hình. Ví dụ SAP về time-dependent dimension phân biệt cách dùng key date truyền qua tham số với cách dùng ngày hiện tại. Cấu trúc của model và đường tiêu thụ quyết định tham số được sử dụng ở đâu; tên `P_KeyDate` tự nó không chứng minh điều gì. Xem nguồn [1] và [2] ở cuối bài.

Đặc biệt cần tách ba lớp:

| Lớp kiểm tra | Bằng chứng cần có | Không đủ để kết luận |
|---|---|---|
| Định nghĩa | Param/variable nào được nối tới quan hệ master hoặc text, điều kiện hiệu lực nào được thực thi? | Một trường có nhãn “Ngày hiệu lực” |
| Giá trị hữu hiệu | Request của run thực sự truyền ngày nào sau default, derivation và mapping? | Giá trị default được chụp trong editor |
| Kết quả | Mã chọn đúng phiên bản thuộc tính/text tại ngày đó, không làm sai tập fact | Một tên nhìn hợp lý hoặc total đúng |

Trong phạm vi trang **Configuring Fields of the Query** của Custom Analytical Queries, SAP mô tả một Date parameter có thể được đặt làm Key Date và một query chỉ có một parameter được đánh dấu Key Date. Đây là giới hạn của chức năng được tài liệu mô tả, không phải mệnh lệnh gộp mọi trường ngày vào cùng một biến, cũng không chứng minh mọi tenant có cùng đường tạo query. Kiểm tra app và release thực tế trước khi áp dụng [3].

Với SAP Datasphere analytic model có association tới dimension/text phụ thuộc thời gian, reference date variable là cơ chế riêng để chọn ngày tham chiếu cho đường tiêu thụ, bao gồm SAC. Cần kiểm tra variable được dùng, giá trị mặc định hoặc suy dẫn và mapping của model, thay vì chỉ kiểm tên prompt [4].

Trong BW, query key date cũng liên quan tới việc chọn master data phụ thuộc thời gian. Không lấy hành vi của một BEx query cổ điển làm bằng chứng rằng một SQL preview hoặc mọi CDS consumer sẽ làm giống hệt [5].

**Không mặc định key date chỉ đổi chữ.** Có query nghiệp vụ dùng ngày làm đầu vào tính chỉ tiêu. Chẳng hạn SAP mô tả `P_KeyDate` cho tính key figure, `P_CreationDate` và `P_CreationTime` cho ngày/giờ cutoff chọn journal entry trong query ADB được dẫn ở [9]. Đối với từng query được chọn, phải kiểm cả ảnh hưởng tới tập fact, phép tính và thuộc tính; chỉ sau đó mới xác định kiểm thử nào nên giữ nguyên amount.

## 3. Viết hợp đồng hiệu lực trước khi thử giao diện

Một phiếu có thể ngắn nhưng phải đủ để người khác tự tạo kết quả kỳ vọng.

| Trường trong hợp đồng | Nội dung phải chốt |
|---|---|
| Danh tính đường chạy | Product/edition/release, query, provider, app/service và model nếu có |
| Chỉ tiêu và grain fact | Đã ghi sổ hay chưa; một dòng là gì; dấu, currency, đơn vị; khóa có nguồn |
| Trường ngày chọn fact | Posting Date, Document Date hay trường khác; khoảng và quy tắc biên |
| Đối tượng phụ thuộc thời gian | Dimension, text, hierarchy hoặc chỉ tiêu nào dùng ngày nào |
| Chính sách thời gian | Một key date chung, ngày từng fact hoặc một chính sách khác được duyệt |
| Giá trị key date hữu hiệu | Giá trị cụ thể; lấy từ người dùng, default, derivation hay tham số của caller |
| Khoảng hiệu lực | Cột From/To, Date hay timestamp, có/không bao hàm biên; xử lý khoảng hở/chồng |
| Khóa đối tượng | Miền nguồn, đơn vị tổ chức, controlling area hoặc thành phần cần thiết của đúng đối tượng |
| Ngôn ngữ | Requested language, giá trị gửi xuống nguồn, mapping mã và đường fallback đã duyệt |
| Dữ liệu có thể tái lập | Phiên bản fact, phiên bản master/text/hierarchy, cutoff và bản công bố |
| Người dùng | Phạm vi được phép xem tổng, chi tiết, text/value help và đường xuất |
| Expected | Tập khóa fact, số đối tác mỗi khóa, subgroup, tổng và tên/nhãn tại các mốc biên |

Trong Datasphere, Business Date From/To thể hiện hiệu lực theo góc nhìn nghiệp vụ; System Date Created At hoặc Last Changed At là loại thông tin khác. Việc thêm cột ngày hệ thống không tự biến nó thành ngày hiệu lực [6]. Với text, ngôn ngữ là một phần ngữ cảnh xác định bản text, không phải một tiêu chí có thể bỏ qua khi cần lấy nhanh một tên.

Không áp một quy ước khoảng hiệu lực cho mọi công nghệ. Trong bộ mẫu của bài, các khoảng là **ngày, đóng hai đầu**: `From <= key_date <= To`. Khi triển khai, phải đọc đúng semantic và predicate của runtime. Nếu nguồn dùng khoảng nửa mở, timestamp hoặc quy ước khác, expected tại biên phải được tính lại theo hợp đồng nguồn.

Một date-only do người dùng nhập như `2026-11-30` không nên bị đổi sang một ngày khác bằng chuyển múi giờ tùy tiện. Nhưng nếu default được suy từ “ngày hiện tại”, cần ghi đồng hồ/múi giờ và giá trị cuối cùng. Hai run quanh nửa đêm có thể nhận hai ngày khác nhau dù cùng tên variant.

## 4. Quy trình kiểm chứng theo tập khóa và phiên bản

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và khoảng fact"] --> B["Chọn chính sách thời gian cho từng đối tượng"]
    B --> C["Ghi query, consumer và phiên bản"]
    C --> D["Đọc giá trị ngày và ngôn ngữ hữu hiệu"]
    D --> E["Cố định fact F và master/text M"]
    E --> F["Đếm bản hiệu lực theo từng khóa"]
    F --> G{"Mỗi quan hệ bắt buộc có đúng một bản?"}
    G -->|Không| H["Tách thiếu, chồng và fallback; chưa công bố"]
    G -->|Có| I["Tính subgroup, text và total kỳ vọng"]
    H --> I
    I --> J["Chạy biên ngày và tài khoản đại diện"]
    J --> K["So khóa, amount, nhóm, text và quyền"]
    K --> L["Lưu run evidence hoặc gap có người xác nhận"]
```

Không coi nhánh H là cho phép lờ lỗi rồi duyệt total. Với thiếu text không làm thay đổi định nghĩa chỉ tiêu, chính sách có thể cho giữ fact và hiển thị mã/fallback kèm trạng thái. Với hai bản thuộc tính cùng có hiệu lực mà không có quy tắc chọn hợp lệ, phải ghi lỗi; không tự chọn `MAX(Text)` hoặc bản đến cuối.

Các bước thực hành trên một cặp query/model cụ thể:

1. Chạy baseline với ID hiển thị cùng text để tránh hai tên giống nhau che hai mã khác nhau.
2. Lưu actual key date và language trong bằng chứng của đúng request. Nếu không có quyền xem request, nhờ owner cung cấp bằng chứng đã loại thông tin không cần thiết; không đoán giá trị ẩn.
3. Tách danh sách khóa fact khỏi danh sách bản master/text. Mỗi fact có thể tham chiếu cùng master, nhưng số tiền không được nhân theo số text.
4. Đếm các bản đủ khóa, đủ ngôn ngữ và đủ điều kiện hiệu lực. Chạy riêng ca 0, 1 và hơn 1 đối tác.
5. So cùng mã ở ngày ngay trước, đúng ngày bắt đầu và ngay sau điểm chuyển. Không chỉ thử hai ngày cách xa nhau.
6. Đổi ngôn ngữ trong cùng phạm vi fact/ngày/role để kiểm amount và tập khóa; text được phép đổi đúng hợp đồng.
7. Chạy lại ở consumer đích. Preview của tầng khác chỉ là một bằng chứng thành phần, không thay kết quả của query đã bàn giao.
8. Lưu kết luận có phạm vi: đã đạt về text tại M1 không đồng nghĩa đã đạt quyền export hoặc đã tái lập mọi phiên bản cũ.

## 5. Sản phẩm mẫu: cùng 200 nhưng bốn cách diễn giải cơ cấu

### 5.1. Hợp đồng của bộ dữ liệu học tập

Tất cả mã, query và run dưới đây là **giả lập phục vụ tính tay**, không phải tên CDS hoặc kết quả tenant thật. Nguồn S1/client100, ledger0L, currency VND. Measure `Revenue` là doanh thu signed theo quy ước kinh doanh của mẫu; dấu FI nguồn của các dòng REV tương ứng bằng `−Revenue`. Chỉ dùng đúng các dòng đã ghi sổ trong tháng 11/2026 theo Posting Date.

Grain là một accounting-line trong scope đã chọn. Các ID R1–R8 là nhãn ngắn; khóa thực hành đầy đủ là `(S1,100,Company,FiscalYear,JournalEntry,Line,Ledger)`. Một `OrganizationKey` của model gồm nguồn/client, controlling area K1, Company và PC. Đây là khóa ngữ cảnh của model mẫu; không tuyên bố PC trong mọi SAP system có cùng khóa vật lý.

| Fact | Công ty | PC | Posting Date | Revenue, triệu VND | Vai trò |
|---|---|---|---|---:|---|
| R1 | A | PC01 | 05/11/2026 | +100 | Hóa đơn |
| R2 | A | PC01 | 20/11/2026 | −20 | Giảm doanh thu |
| R3 | A | PC02 | 25/11/2026 | +50 | Ghi nhận gốc |
| R4 | A | PC02 | 26/11/2026 | −50 | Đảo của R3 |
| R5 | B | PC01 | 12/11/2026 | +60 | Hóa đơn khác công ty |
| R6 | B | PC03 | 15/11/2026 | +40 | Hóa đơn |
| R7 | B | PC03 | 28/11/2026 | −10 | Giảm doanh thu |
| R8 | B | PC04 | 30/11/2026 | +30 | Hóa đơn |
| **Tổng F0** | **A+B** | | **Tháng 11** | **200** | **8 khóa, không bỏ cặp net-zero** |

Tính độc lập: A=`100−20+50−50=80`; B=`60+40−10+30=120`; toàn scope=`200`; signed FI tương ứng `−200`. Các khoản của hai công ty đều VND nên được cộng trong hợp đồng này.

Phiên bản master M1 có các bản sau. Mỗi khoảng đóng hai đầu. Các ngày vô hạn được ghi dài để dễ đọc, không quy định định dạng lưu trong hệ thống thật.

| Công ty/PC | Valid From | Valid To | Nhóm phân tích tại M1 |
|---|---|---|---|
| A/PC01 | 01/01/2026 | 15/11/2026 | NORTH |
| A/PC01 | 16/11/2026 | 31/12/9999 | DIGITAL |
| A/PC02 | 01/01/2026 | 31/12/9999 | WEST |
| B/PC01 | 01/01/2026 | 31/12/9999 | SOUTH |
| B/PC03 | 01/01/2026 | 30/11/2026 | SOUTH |
| B/PC03 | 01/12/2026 | 31/12/9999 | CENTRAL |
| B/PC04 | 01/01/2026 | 31/12/9999 | EAST |

Text được quản lý riêng, có cùng khóa ngữ cảnh đối tượng, Language và khoảng hiệu lực. Dữ kiện cần dùng:

| Đối tượng | Thời gian | Text vi | Text en |
|---|---|---|---|
| A/PC01 | Đến 15/11 | Bán hàng Bắc | Northern Sales |
| A/PC01 | Từ 16/11 | Bán hàng số | Digital Sales |
| A/PC02 | Cả năm | Kênh đối tác | Partner Channel |
| B/PC01 | Cả năm | Bán hàng Nam | Southern Sales |
| B/PC03 | Đến 30/11 | Dịch vụ Nam | Southern Services |
| B/PC03 | Từ 01/12 | Dịch vụ Trung tâm | Central Services |
| B/PC04 | Cả năm | **Không có bản vi** | Special Projects |

Chính sách riêng được duyệt cho case: requested `vi`, nếu thiếu bản vi đúng ngày thì dùng en đúng ngày, cuối cùng hiển thị mã; luôn lưu requested/resolved language và trạng thái fallback. Đây **không phải fallback mặc định chung của SAP**. Không được dùng bản vi hết hiệu lực thay cho en còn hiệu lực chỉ để ô không rỗng.

### 5.2. Bốn run có thể cùng total nhưng khác subgroup

Giữ nguyên F0/M1, Posting Date tháng 11, role U-AB. Chỉ đổi chính sách ngày của dimension và text tương ứng.

| Run | Chính sách | NORTH | DIGITAL | WEST | SOUTH | CENTRAL | EAST | Tổng |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| K15 | Một ngày chung 15/11 | 80 | 0 | 0 | 90 | 0 | 30 | 200 |
| K30 | Một ngày chung 30/11 | 0 | 80 | 0 | 90 | 0 | 30 | 200 |
| K05 | Tái trình bày tại 05/12 | 0 | 80 | 0 | 60 | 30 | 30 | 200 |
| ROW | Ngày từng fact là ngày tham chiếu | 100 | −20 | 0 | 90 | 0 | 30 | 200 |

Các ô 0 trong bảng trên dùng để trình bày số học; **không chứng minh query phải tạo mọi member không có fact**. Cần quy định riêng việc hiển thị member rỗng hoặc zero suppression. WEST có R3/R4 net0 nên ca kiểm chi tiết vẫn phải giữ hai khóa nếu đầu ra chi tiết được yêu cầu.

Giải thích ROW: R1 ngày05/11 thuộc NORTH100, R2 ngày20/11 thuộc DIGITAL−20. Còn K30 gán cả hai dòng theo cơ cấu tại30/11, nên DIGITAL=`100−20=80`. Không dùng phép tính ROW làm oracle cho hợp đồng K30.

Text A/PC01 trong K15 là “Bán hàng Bắc”, trong K30/K05 là “Bán hàng số”; ROW có hai cách diễn giải theo ngày từng dòng. Nếu consumer chỉ nhận một key date chung, **không giả lập ROW bằng đổi tên một prompt**. Phải xác minh model/đường dùng có thể thực hiện per-fact-date, hoặc ghi một yêu cầu mô hình khác.

### 5.3. Bằng chứng phải giữ nguyên ngoài subgroup

| Đối chiếu | Expected cho K15, K30, K05, ROW |
|---|---|
| Fact trước làm giàu | 8 khóa; A80/B120/tổng200 |
| Sau làm giàu theo chính sách hợp lệ | Không nhân hay mất fact; vẫn 8 khóa và cùng số tiền |
| A/PC01 | Hai khóa; net80; không lẫn B/PC01 |
| A/PC02 | Hai khóa +50/−50; net0 nhưng không coi là chưa phát sinh |
| B/PC03 | Hai khóa; net30; text/nhóm đổi theo chính sách ngày |
| B/PC04 | Một khóa +30; fallback en đã được chấp nhận và đánh dấu |
| Ngôn ngữ vi so en | Cùng tập fact và amount; không yêu cầu chữ hiển thị giống nhau |

Ba quyết định thiết kế của case:

1. **Tách period chọn fact khỏi key date diễn giải master.** Nhờ vậy K05 vẫn là doanh thu tháng11, không vô tình thành doanh thu tháng12.
2. **Giữ mã đủ miền và số đối tác hiệu lực theo từng khóa.** PC01 của A và B không bị nhập thành một đối tượng; thay text không thay identity.
3. **Đóng băng cả F0 lẫn M1 khi cần tái lập R0.** Key date30/11 chỉ chọn hiệu lực; nó không tự phục hồi bản master từng được biết vào02/12.

### 5.4. Những ca sai độc lập

Mỗi dòng bắt đầu lại từ F0/M1. Không cộng dồn lỗi giữa các ca.

| Ca | Thay đổi riêng | Kết quả kỳ vọng để chẩn đoán |
|---|---|---|
| E-TIME | Nối tất cả phiên bản thuộc tính, bỏ điều kiện ngày | A/PC01 và B/PC03 mỗi dòng khớp2 bản; 12 dòng sau join; total310 thay vì200 |
| E-TEXT | K30 dùng inner join vào text vi, không thực hiện fallback đã duyệt | R8 mất; 7 khóa, B90, tổng170: không đạt |
| E-OVERLAP | Thêm bản text vi A/PC01 cùng hiệu lực30/11, rồi join trực tiếp text vào fact | Hai dòng A/PC01 bị lặp; 10 dòng, tổng280; không tự khử bằng DISTINCT amount |
| E-NETZERO | Bỏ R3 và R4 | Chỉ còn6 khóa; A80/B120/tổng200 vẫn đúng: không đạt chi tiết |
| E-DEFAULT | Run được yêu cầu K30 nhưng key date hữu hiệu là05/12 | Total200 vẫn đúng; SOUTH60/CENTRAL30 thay SOUTH90; sai hợp đồng R0 |
| E-LANG | Yêu cầu vi nhưng actual request gửi en | Amount có thể đúng200; text và danh tính run không đáp ứng yêu cầu đã giao |

Không kết luận runtime SAP nhất định sẽ cộng trùng trong mọi loại text association. Các ca join trên là **kết quả của phép nối minh họa đã mô tả**. Nếu engine báo lỗi, loại bản hoặc có cách giải khác, ghi đúng hành vi thực tế và vẫn kiểm chứng hợp đồng uniqueness; một lời khai cardinality không sửa được dữ liệu hiệu lực mâu thuẫn. Tài liệu master-data association của SAP nêu yêu cầu duy nhất theo thời điểm và rủi ro nhân key figure khi mô hình không thỏa điều kiện [7].

### 5.5. Hai thay đổi sau bản công bố

R0 đã công bố theo F0/M1, K30, requested vi. Ngày07/12, owner sửa master hồi tố: A/PC01 từ16/11 thuộc nhóm COMMERCE, text thành “Thương mại số”. Gọi bản mới M2. Không có fact mới trong ca này.

- Chạy F0/M2, K30 vẫn có A80/B120/tổng200, nhưng COMMERCE80 thay DIGITAL80.
- Muốn tái lập đúng R0 phải có M1 hoặc bằng chứng tương đương được quản lý. Nhập lại30/11 trên master hiện hành M2 chưa đủ.
- Muốn tái trình bày theo sửa đổi, tạo phiên bản kết luận mới và mô tả thay đổi master; không sửa âm thầm file R0.

Ca độc lập khác: ngày08/12 nhận R9 của A/PC01, Posting Date30/11, Revenue−5. F1 có9 khóa, A75/B120/tổng195. Nếu dùng M1/K30 thì DIGITAL75; dùng M2/K30 thì COMMERCE75. Cả **số tiền** lẫn **nhãn phân bổ** cần có trục phiên bản riêng, không quy mọi khác biệt cho key date.

## 6. Chạy qua consumer mà không suy rộng từ preview

| Đường dùng | Cần kiểm chứng trong đúng hệ thống | Ranh giới cần nhớ |
|---|---|---|
| CDS analytical query | Metadata/association/parameter; actual request; member/text và amount sau analytic runtime | SQL preview không tự chứng minh semantics của analytical query |
| Custom Analytical Queries | Date parameter nào được đặt Key Date; cách cấp giá trị, preview và query được dùng sau publish | Hành vi app phải đọc theo edition/release; không mặc định cùng nút hoặc cùng default |
| BW/4HANA query | Query key date, variable, master/text/hierarchy liên quan và phiên bản đã nạp | Key date không thay chứng cứ thời điểm master được nạp hoặc sửa hồi tố |
| Datasphere analytic model | Time dependency, association, reference date variable, effective value và language của consumer | Đặt semantic type cho một cột chưa chứng minh association/mapping đã đúng |
| SAC tiêu thụ nguồn | Connection/model/query, prompt thực tế và ngữ cảnh story; đối chiếu ID+text, subtotal, export theo quyền | Đổi language hoặc mở lại story không được coi là đóng băng dữ liệu |

Các ràng buộc thời gian có thể nằm ở nhiều lớp. Nếu text đúng tại data preview nhưng sai ở story, thu thập giá trị hữu hiệu ở cả hai đường thay vì lập tức sửa master. Nếu key date của query và ngày của hierarchy được cấu hình tách biệt, phải mô tả cả hai; không tuyên bố một biến chung đã điều khiển tất cả.

Đối với language, so mã và bản text hợp lệ, không chỉ so ký tự. Một consumer có thể dùng data-access language khác ngôn ngữ giao diện. Chỉ công nhận mapping sau khi có bằng chứng của chính request/model. Không ép một policy fallback của case mẫu lên SAP consumer khác.

Quyền cũng phải được kiểm qua đường tiêu thụ. Với bộ mẫu F0/M1/K30:

| Danh tính | Phạm vi được duyệt | Expected |
|---|---|---|
| U-A | Chỉ công tyA, được chi tiết tương ứng | 4 khóa, net80; DIGITAL80 và WEST0 nếu layout hiển thị; không lộ tổng200 hay chi tiếtB |
| U-B | Chỉ công tyB | 4 khóa, net120; SOUTH90/EAST30, text fallback của PC04 được đánh dấu |
| U-AB | CảA vàB | 8 khóa, net200; subgroup theo K30 |
| U-TOTAL | Chỉ aggregate toàn scope, không chi tiết | Total200 theo thiết kế được duyệt; không xuất danh sách8 khóa để “chứng minh” trái quyền |
| U-0 | Không có tập bảo vệ | Không lộ các dòng, subtotal hoặc total bảo vệ; kết quả bị chặn/rỗng không chứng minh doanh thu0 |

Thử value help/text lookup theo phạm vi được duyệt nếu đó là một đường rò thông tin có thể dùng trong giải pháp. Không tự mở thêm quyền chỉ để hai tài khoản trả cùng total.

## 7. Hồ sơ run để tái lập và phân biệt điều đã biết

Mẫu dưới đây là hồ sơ kiểm thử, không phải cú pháp cấu hình một API SAP.

```yaml
run_id: R0-K30-VI
query_candidate: Q_TIME_TEST
consumer_identity: test_consumer_and_release_to_be_verified
measure_contract: REV_POSTED_V1
fact_selection:
  system: S1
  client: '100'
  companies: [A, B]
  ledger: 0L
  posting_date_from: '2026-11-01'
  posting_date_to: '2026-11-30'
  currency_role: company_currency
  currency: VND
  fact_version: F0
  fact_cutoff: '2026-12-02T08:00:00+07:00'
temporal_interpretation:
  policy: common_key_date
  actual_key_date: '2026-11-30'
  applies_to: [organization_attribute, organization_text]
  interval_rule_for_fixture: closed_date_interval
  master_text_version: M1
text_selection:
  requested_language: vi
  approved_fallback: [en, object_code]
  record_resolved_language: true
expected:
  fact_keys: [R1, R2, R3, R4, R5, R6, R7, R8]
  company_revenue_million_vnd: {A: 80, B: 120}
  total_revenue_million_vnd: 200
  group_revenue_million_vnd: {DIGITAL: 80, WEST: 0, SOUTH: 90, EAST: 30}
  fallback_objects: [B_PC04]
publication:
  status: expected_fixture_not_tenant_result
  owners_to_confirm: [metric_owner, master_text_owner, query_owner, security_owner]
```

Hồ sơ thực tế còn cần tham chiếu tới request/output, bảng đối chiếu khóa và owner đã xác nhận. Không lưu mật khẩu/token trong hồ sơ. Nếu chỉ được xem metadata, ghi “chưa kiểm chứng runtime”; không điền PASS cho actual key date, quyền hoặc số tiền chưa chạy.

Để không lẫn nhiều loại thiếu dữ liệu, bảng kết quả nên có: mã đối tượng; primary text match count; fallback match count; resolved text ID; effective interval; requested/resolved language; trạng thái master/text; số fact và amount được gán. `Không có vi`, `không có master`, `hơn một bản vi` và `không có quyền đọc` là bốn trạng thái khác nhau.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc biểu hiện | Cách sửa cụ thể |
|---|---|---|
| Dùng tháng fact làm key date mà chưa hỏi nghiệp vụ | Chọn31/11 không hợp lệ hoặc dùng một ngày tùy tiện | Chốt chính sách và ngày cụ thể, tách period khỏi key date |
| Mở query sau rồi dùng default “hôm nay” để tái lập tháng cũ | Total đúng nhưng subgroup/text khác R0 | Lưu actual value và phiên bản master/text của bản công bố |
| Cho rằng key date luôn chỉ đổi tên | Bỏ sót query dùng ngày cho tính amount hoặc lựa chọn fact | Đọc lineage của tham số và thử cả tập fact/measure lẫn thuộc tính |
| So K30 với oracle per-fact-date | Coi DIGITAL80 là lỗi so với NORTH100/DIGITAL−20 | Ghi chính sách trong expected và chỉ so cùng hợp đồng |
| Bỏ language khỏi khóa text | Nhiều bản dịch làm tăng đối tác hoặc lấy nhãn ngẫu nhiên | Xác định requested/resolved language và policy fallback có bằng chứng |
| Inner join loại fact thiếu text | Case mất30 và total còn170 | Giữ fact theo contract; hiển thị mã/fallback hoặc chặn công bố theo quy tắc đã duyệt |
| Chọn MAX text khi khoảng hiệu lực chồng | Che lỗi dữ liệu, không biết vì sao bản nào thắng | Đếm0/1/>1 theo khóa/ngày; giao owner sửa khoảng hoặc quy tắc nguồn |
| Chỉ kiểm total200 | Sai subgroup, mất cặpR3/R4 hoặc lộ quyền vẫn qua | Kiểm khóa, số dòng, company, member/text và role riêng |
| Sửa hồi tố master rồi ghi đè báo cáo cũ | Không tái lập được tên/cơ cấu M1 | Quản lý phiên bản công bố và cả hai trục fact/master |
| Cho rằng khai báo semantic bảo đảm mọi consumer giống nhau | Preview đúng, story hoặc extract sai ngữ cảnh | Chạy kiểm cùng contract qua đường bàn giao thực tế, lưu mapping và request |

## 9. Bài thực hành

### Bài 1. Chọn đúng ngày cho hai sản phẩm

Có ba fact Posted tháng11, tổng80 triệu VND, được chốt ở F0 lúc08:00 ngày02/12. Master M1 cho mã X thuộc nhómOLD đến15/11, nhómNEW từ16/11. Chủ chỉ tiêu muốn: (a) tái lập báo cáo tháng11 theo cơ cấu ngày30/11, (b) xem cùng tháng11 theo cơ cấu ngày05/12. Query có một Date parameter được dùng cho time-dependent dimension và text; default là ngày thực thi.

Lập hai phiếu run với tối thiểu: khoảng fact, chính sách key date, actual date cần có, phiên bản fact/master và bằng chứng xác nhận. Nêu vì sao cùng default không đủ.

### Bài 2. Key date chung hay ngày từng fact?

Bộ fact độc lập gồm E1:X ngày10/11 +60; E2:X ngày20/11 −10; E3:Y ngày25/11 +30 triệu VND. X có nhómOLD/text“Cũ” đến15/11, nhómNEW/text“Mới” từ16/11. Y thuộcOTHER cả năm, không có text vi nhưng có en“Other”. Chính sách fallback vi→en đã được chấp nhận.

Tính bảng nhóm và tập khóa cho: K10 dùng ngày10/11 chung; K30 dùng30/11 chung; ROW dùng ngày từng fact. Ghi text của X và cách hiển thị Y. Khi chuyển vi sang en, xác định điều gì phải giữ nguyên và điều gì được đổi.

### Bài 3. Dòng thừa, dòng thiếu và mốc biên

Bộ đầu vào riêng: E1:X ngày10/11 +60; E2:X ngày20/11 −10; E3:Y ngày25/11 +30 triệu VND, cùng tháng11/2026. X có bản OLD/text vi“Cũ” đến15/11 và NEW/text vi“Mới” từ16/11; Y có một bản thuộc nhóm OTHER cả năm, thiếu text vi nhưng có một bản en“Other” còn hiệu lực. Baseline giữ fact và dùng fallback vi→en đã duyệt.

Ca O độc lập: tại key date16/11, X có thêm một bản text vi nên có hai bản cùng hiệu lực; phép nối thẳng text vào fact trả cả hai bản. Ca G độc lập: vẫn tại key date16/11, không có text chồng của ca O, nhưng bỏ fallback và inner join text vi nên Y không khớp. Hai ca đều bắt đầu từ ba fact gốc.

Tính số dòng và total của từng ca, chỉ ra test không thể bỏ qua. Thiết kế bốn mốc biên cho X nếu khoảng cũ đóng hai đầu tới15/11 và khoảng mới bắt đầu16/11. Được phép chọn ngẫu nhiên một text để đủ một dòng không?

### Bài 4. Tái lập bản cũ sau sửa master và nhận fact muộn

Bộ đầu vào độc lập: F0 có8 khóa, A gồmR1/R2/R3/R4 với net80, B gồmR5/R6/R7/R8 với net120, tổng200 triệu VND. M1 tại30/11 phân bổ A thành DIGITAL80/WEST0, B thành SOUTH90/EAST30. DIGITAL80 thuộc A/PC01; WEST0 vẫn có hai fact đối ứng và không bị xóa khỏi tập khóa. M2 chỉ sửa hồi tố A/PC01 trong cùng khoảng hiệu lực thành COMMERCE và text“Thương mại số”; các đối tượng khác không đổi. F1 thêmR9 củaA/PC01, Revenue−5, Posting Date30/11 nhưng đến sau cutoffF0. U-A chỉ được xem A và chi tiết A; U-0 không được xem tập bảo vệ. Cả ba run dưới đây dùng U-AB được xem cả hai công ty, actual key date30/11/2026 và Posting Date tháng11/2026:

- P dùng F0/M1;
- Q dùng F0/M2;
- R dùng F1/M2.

Lập bảng expected về khóa, A/B/tổng và subgroup. Một người muốn ghi đè P bằng R vì “đều chọn30/11”. Viết quyết định bàn giao, hai loại bằng chứng phải giữ và ba ca hồi quy cụ thể, gồm một ca U-A và một ca U-0.

## 10. Câu hỏi tự kiểm tra

1. Tại sao đổi key date từ30/11 sang05/12 có thể giữ nguyên total nhưng vẫn làm báo cáo sai yêu cầu?
2. Một ô text đúng có chứng minh query đã nhận đúng key date và ngôn ngữ không? Cần thêm gì?
3. Vì sao key date nghiệp vụ không tự tái lập được bản master trước một lần sửa hồi tố?
4. Nếu cùng mã thiếu text vi, làm sao phân biệt thiếu dịch với thiếu master hoặc bị hạn chế quyền?
5. Khi một query nghiệp vụ dùng ngày để tính key figure, có được dùng quy tắc “đổi ngày không được đổi amount” của case này cho nó không?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành</summary>

**Bài1.** Hai run cùng chọn Posting Date01/11–30/11, measure và role đã chốt, fact F0; không đổi sang fact tháng12 chỉ vì ngày cơ cấu ở tháng12.

| Sản phẩm | Chính sách và actual key date | Phiên bản/bằng chứng |
|---|---|---|
| Tái lập tháng11 tại cơ cấu cuối tháng | Common key date30/11/2026 | F0 và M1 đã dùng; actual request, bảng khóa fact và bản master/text hiệu lực tại30/11 |
| Tái trình bày cùng tháng11 tại05/12 | Common key date05/12/2026 | Vẫn F0; chốt bản master/text dùng cho sản phẩm mới, lưu khác biệt với M1 và ngày hữu hiệu |

Các dữ kiện chỉ cho biết X đổi từ16/11, không cho phép suy mọi đối tượng khác ở30/11 và05/12 đều như nhau. Phải kiểm toàn scope. Default là ngày thực thi có thể đổi theo ngày chạy và không chứng minh hai ngày được yêu cầu đã được dùng. Người xác nhận ngữ nghĩa chốt chính sách; query owner cung cấp mapping và actual value; master owner xác nhận bản hiệu lực.

**Bài2.** Có ba khóa, tổng80 ở mọi run hợp lệ; X net50, Y30.

| Run | OLD | NEW | OTHER | Text X | Y |
|---|---:|---:|---:|---|---|
| K10 | 50 | 0 | 30 | Cũ cho cảE1/E2 | GiữE3, dùngen“Other”, đánh dấu fallback |
| K30 | 0 | 50 | 30 | Mới cho cảE1/E2 | Như trên |
| ROW | 60 | −10 | 30 | E1 dùngCũ; E2 dùngMới | Như trên |

Khi đổi vi sangen, cùng fact version, key date/policy và role phải giữE1/E2/E3, amount và phân bổ nhóm đã định nghĩa. Y dùng trực tiếp bản en“Other”: đây không còn là fallback từ yêu cầu vi. Đề chưa cung cấp text en của X, nên không thể viết tên en cụ thể hoặc đánh PASS cho nhãn X; phải bổ sung bản en đúng hiệu lực hoặc quy tắc xử lý thiếu text do owner duyệt. Chữ được đổi theo đúng bản en; không được gộp hai mã chỉ vì có cùng description. Không yêu cầu text en giống text vi và không suy fallback theo chính sách của consumer khác.

**Bài3.**

| Ca độc lập | Dòng sau join | Khóa fact duy nhất | Tổng | Kết luận |
|---|---:|---:|---:|---|
| O: X có2 bản text | 5 | 3 | `60×2−10×2+30=130` | Sai uniqueness;E1/E2 bị nhân |
| G: inner join vi làm mấtY | 2 | 2 | `60−10=50` | ThiếuE3 và30; sai policy giữ fact/fallback |

Kiểm số đối tác từng fact và anti-join thiếu/dư, không chỉ đếm distinct hoặc so text. Kiểm biên trên baseline không chèn lỗi chồng:14/11 và15/11 chọn bảnOLD của X;16/11 và17/11 chọn bảnNEW, mỗi mốc có đúng một bản text vi của X. Riêng ca O tại16/11 có2 bản và phải FAIL uniqueness; không áp expected1 của baseline cho dữ liệu lỗi. Y vẫn có0 bản vi,1 bản en hợp lệ và được giữ bằng fallback; thiếu vi đã được duyệt không đồng nghĩa mọi quan hệ đều phải có primary match1. Không dùng chọn ngẫu nhiên/MAX vì chưa có quy tắc nghiệp vụ hoặc nguồn nào cho phép quyết định bản thắng.

**Bài4.**

| Run | Fact/master | Số khóa | A | B | Tổng | Phân bổ nhóm đầy đủ |
|---|---|---:|---:|---:|---:|---|
| P | F0/M1 | 8 | 80 | 120 | 200 | DIGITAL80, WEST0, SOUTH90, EAST30 |
| Q | F0/M2 | 8 | 80 | 120 | 200 | COMMERCE80, WEST0, SOUTH90, EAST30 |
| R | F1/M2 | 9 | 75 | 120 | 195 | COMMERCE75, WEST0, SOUTH90, EAST30 |

P và Q có cùng tập khóa `{R1,R2,R3,R4,R5,R6,R7,R8}`; R có đúng tập đó cộng R9. WEST0 không phải bằng chứng không có fact: phải giữ hai khóa đối ứng của nó trong kiểm tra chi tiết.

Không ghi đè P. Q là tái trình bày master; R thêm thay đổi fact và master. Giữ danh tính/cutoff của P, ghi nguồn sửa hồi tố vàR9. Nếu quy trình cho phép công bố phiên bản mới, chủ chỉ tiêu xác nhận195 và ý nghĩa tái trình bày; master owner xác nhậnM2; query owner chứng minh actual key date và mapping; security owner xác nhận phạm vi chạy.

Hai nhóm bằng chứng bắt buộc: (1) bằng chứng fact/cutoff, tập8 so9 khóa vàR9−5; (2) bằng chứng master/text M1/M2, khoảng hiệu lực, nhóm/text cũ–mới cùng actual key date. Chỉ ảnh màn hình ngày30/11 không đủ cho cả hai.

| Ca hồi quy | Đầu vào | Expected và bằng chứng |
|---|---|---|
| REC-P | U-AB, F0/M1,30/11, period tháng11 | 8 khóa, A80/B120/200, DIGITAL80; lưu runID và bảnM1 |
| SEC-A | U-A, F1/M2,30/11, cùng selection | 5 khóaA,75; COMMERCE75, không lộB120 hoặc tổng195; so tham chiếu giới hạn quyền |
| SEC-0 | U-0, thử aggregate/chi tiết/export của tập bảo vệ | Không nhận các khóa hoặc số tiền bảo vệ; ghi kết quả chặn/rỗng theo thiết kế, không gọi đó là doanh thu0 |

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra</summary>

1. Vì key date có thể chọn cơ cấu/nhãn khác mà không đổi fact. Case K30 vàK05 cùng200 nhưng SOUTH90 khác SOUTH60/CENTRAL30. Sai phân bổ vẫn là sai báo cáo.
2. Không. Một đối tượng có thể cùng text qua nhiều ngày hoặc nhiều ngôn ngữ. Cần actual request/value, mapping, nguồn text/version và các mã có thay đổi tại mốc biên.
3. Key date chọn hiệu lực theo ngày; bản hiện hành đã sửa hồi tố có thể có cùng khoảng nhưng nội dung khác. Cần phiên bản master/text hoặc bằng chứng tái lập được quản lý.
4. Kiểm object key, master match, primary/fallback match và quyền của đường dùng riêng; không quy mọi ô rỗng về thiếu dịch. Nếu không có quyền xác minh, ghi chưa biết và giao owner, không mở rộng quyền tùy tiện.
5. Không. Phải đọc lineage tham số và định nghĩa chỉ tiêu của query đó. Quy tắc amount bất biến của case chỉ áp cho các run cố địnhF0 mà thay đổi thuần diễn giải thuộc tính/text như đã mô tả.

</details>

## 12. Checklist nghiệm thu thời gian và văn bản

- [ ] Đã chốt rõ trường ngày và khoảng chọn fact, không gọi chung mọi ngày là Date.
- [ ] Mỗi dimension/text/hierarchy liên quan có chính sách thời gian được xác nhận.
- [ ] Actual key date được lưu sau default/derivation/mapping của đúng run.
- [ ] Đã phân biệt key date dùng cho thuộc tính với ngày dùng cho tính measure nếu query có cả hai.
- [ ] Khóa đủ miền và ngôn ngữ được kiểm trước khi đếm bản hiệu lực.
- [ ] Quy tắc biên khoảng có expected ngay trước/đúng/sau ngày chuyển.
- [ ] Trạng thái0/1/>1 bản và chính sách thiếu/chồng được ghi riêng, không che bằng MAX hoặc DISTINCT amount.
- [ ] Cùng fact/policy/role giữ đúng khóa và amount khi chỉ đổi text hoặc ngôn ngữ.
- [ ] Expected gồm subgroup, mã/text và cặp net-zero, không chỉ toàn total.
- [ ] Fact version, master/text version, cutoff và bản công bố được nhận diện riêng.
- [ ] Đã thử tài khoản phạm vi hẹp/không quyền và các đường chi tiết/export được bàn giao.
- [ ] Kết luận phân biệt expected học tập, bằng chứng đã chạy và phần runtime còn chưa xác minh.

## 13. Tài liệu tham khảo

Các liên kết là tài liệu SAP chính thức đã được kiểm tra theo tiêu đề/nội dung liên quan. Chọn edition, release, model và consumer tương ứng khi áp dụng; bộ mẫu và chính sách interval/fallback trong bài là thiết kế học tập, không phải cấu hình mặc định của sản phẩm.

1. [SAP — Text in CDS](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361382581.html): tra text trong analytical CDS, biểu diễn key/text và ngữ nghĩa text phụ thuộc thời gian; không suy từ nhãn trường sang hành vi mọi consumer.
2. [SAP — CDS Dimension with Time-Dependent Attributes](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/4224888695.html): đối chiếu mô hình thuộc tính phụ thuộc thời gian, ngày hiện tại và key date qua tham số trong ví dụ CDS.
3. [SAP S/4HANA Cloud — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html): phần User Input Filters mô tả Date parameter được đặt Key Date và giới hạn một Key Date parameter của query trong phạm vi tính năng này.
4. [SAP Datasphere — Create a Reference Date Variable](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a2d060ee364440dab656557ba42c20b4.html): tra reference date của analytic model có association tới dimension/text phụ thuộc thời gian và cách nguồn cấp giá trị cần được xác minh.
5. [SAP NetWeaver 7.50 — Query Properties](https://help.sap.com/docs/SAP_NETWEAVER_750/73e6551e26244281884fd2fa36cdb678/1e99ea3bd7896f58e10000000a11402f.html): nguồn về key date trong query BW cổ điển; dùng đúng phạm vi sản phẩm, không áp nguyên giao diện sang CDS hoặc Datasphere.
6. [SAP Datasphere — Specify Semantic Types for Measures and Attributes](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html): phân biệt Business Date At/From/To với thông tin ngày hệ thống, cùng semantic ngôn ngữ và text.
7. [SAP — Master Data Association in CDS](https://help.sap.com/docs/SUPPORT_CONTENT/abapcdsaq/3361382321.html): tra điều kiện duy nhất của master theo thời điểm và rủi ro nhân key figure khi quan hệ không đáp ứng điều kiện mô hình.
8. [SAP Datasphere — Create a Variable in an Analytic Model](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/cdd8fa0fd74b495584dca343432f2814.html): phân biệt standard/filter/restricted-measure/reference-date variable; chọn đúng loại thay vì coi mọi biến là bộ lọc toàn tập.
9. [SAP S/4HANA Cloud — ADB Key Figures - Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/696be444127b4f6ab29c3ec2fbcef5a1.html): ví dụ nghiệp vụ có tham số ngày phục vụ tính key figure và thời điểm cutoff chọn journal entry, cho thấy phải kiểm ngữ nghĩa từng query.
