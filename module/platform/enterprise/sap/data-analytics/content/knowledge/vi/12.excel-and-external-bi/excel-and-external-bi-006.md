# Kiểm tra mã, tên, phân cấp và tiền tệ khi nhập dữ liệu

> **Trọng tâm bài học:** Kiểm chứng một lượt nhập giữ nguyên định danh, tên đúng ngôn ngữ, vị trí phân cấp tại ngày chốt và cặp số tiền–tiền tệ từ chứng từ SAP. **Nguyên tắc cốt lõi:** Đối chiếu khóa, số lần xuất hiện và phân bổ có đơn vị tại từng bước; tổng phẳng khớp hay định dạng đẹp không thay thế bằng chứng ngữ nghĩa và ngoại lệ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định grain và khóa đủ phạm vi, giữ nguyên mã có số 0 đầu hoặc chuỗi dài qua bước nhập.
2. Kiểm tra khóa text, ngôn ngữ và số lần khớp để phân biệt thiếu tên, trùng nhãn và phép ghép nhân dòng.
3. Đối chiếu hierarchy, phiên bản, ngày chốt và đường về root mà không loại mất fact chưa phân loại.
4. Tách số tiền, currency, locale, precision/scale và định dạng để không tạo phép đổi tiền hoặc tổng trộn sai nghĩa.
5. Tính lại bộ số kiểm soát của fixture và phát hiện các ca tổng đúng nhưng sai khóa, mất dòng 0 hoặc đổi nhánh.
6. Lập hồ sơ nghiệm thu có kỳ vọng, quan sát, ngoại lệ và giới hạn runtime cho đúng đường nhập đã được phép.

Một bảng nhập từ SAP có thể giữ đúng tổng tiền mà vẫn gộp nhầm hai đối tượng, đặt chi phí vào sai nhánh tổ chức hoặc biến một khoản chưa xác định đơn vị thành số có vẻ hợp lệ. Vì vậy, “đã tải được dữ liệu” và “đã giữ được ngữ nghĩa dữ liệu” là hai kết luận khác nhau.

Trong chương **Excel và BI ngoài SAP**, bài này đi theo một bộ chứng từ từ đầu vào đến bảng phân tích. Người học sẽ kiểm tra bốn lớp: định danh bằng mã, mô tả bằng tên, đường tổng hợp bằng phân cấp và ý nghĩa của số tiền cùng đồng tiền. Kết quả cần có là hồ sơ đối chiếu truy ngược được tới khóa nguồn, không chỉ một ảnh chụp PivotTable có tổng khớp.

Toàn bộ dữ liệu, mã, tên tổ chức và số tiền trong bài là **giả lập**. Các đoạn Power Query chỉ xử lý bảng hằng được viết ngay trong bài; không mở kết nối SAP, không cần thông tin đăng nhập, không thay quyền và không công bố báo cáo. Kết quả kỳ vọng được tính từ fixture, chưa phải kết quả thực thi Excel, Power BI hay SAP.

## 1. Chốt hợp đồng nhập trước khi sửa kiểu dữ liệu

### 1.1. Bốn câu hỏi phải trả lời riêng

| Lớp cần kiểm tra | Câu hỏi đúng | Một bằng chứng chưa đủ |
|---|---|---|
| Mã và khóa | Dòng này vẫn đại diện cho đúng đối tượng nguồn nào? | Ô nhìn có đủ số 0 ở đầu |
| Tên và ngôn ngữ | Tên đang mô tả đúng khóa, ngôn ngữ và thời điểm nào? | Tên giống tên trên một màn hình SAP |
| Phân cấp | Thành viên thuộc cây, phiên bản và nhánh nào tại ngày chốt? | Các cột Level 1–3 có dữ liệu |
| Tiền tệ | Số đang đo đại lượng nào, bằng đồng tiền nào, có đổi tiền hay chỉ đổi định dạng? | Cột có ký hiệu `$` hoặc được đặt kiểu Currency |

Mỗi lớp có một cách làm sai mà tổng toàn bảng không phát hiện được. Ví dụ, đổi tên “Kinh doanh” thành “Sales” không làm thay đổi tiền; đưa một trung tâm từ nhánh SELL sang OPS cũng không đổi tổng phẳng. Nhưng cả hai việc có thể làm kết luận theo phòng ban sai.

### 1.2. Không dùng một hướng dẫn nhập cho mọi nguồn SAP

Trước khi thao tác, ghi tên kỹ thuật của đối tượng nguồn, sản phẩm/phiên bản, connector, chế độ kết nối, các trường đã chọn và danh tính hiệu lực. Có thể đang đọc một BW Query qua giao diện đa chiều, một bảng/view SQL được công bố hoặc một tệp xuất được phép. Ba đường này không có cùng khả năng chuyển khóa, text, hierarchy và thuộc tính measure.

Với BW Import, cần phân biệt characteristic đang hiển thị tên với thuộc tính khóa có thể được chọn thêm. Với BW DirectQuery, không được giả định có thể dùng y nguyên các bước Power Query hoặc truy xuất các thuộc tính như ở Import. Tài liệu [Microsoft về điều hướng đối tượng SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects) phân biệt các lựa chọn theo chế độ. Bài không yêu cầu chuyển chế độ hoặc đổi cấu hình nguồn để làm cho hướng dẫn chạy được.

Nếu giao diện đã trả dữ liệu ở cấp tổng hợp, không tự gọi số dòng kết quả là số dòng chứng từ. Hợp đồng phải ghi rõ grain, tức một dòng đại diện cho cái gì. Muốn chứng minh đúng khóa dòng cần một đầu ra chi tiết được phép hoặc bằng chứng truy vết tương ứng, không dựng lại chứng từ từ tổng.

### 1.3. Phiếu hợp đồng của tình huống học tập

| Mục | Giá trị cố định trong bài |
|---|---|
| Bộ dữ liệu | IMP-SEM-06, snapshot S1 |
| Nguồn/client | SYN / `100` |
| Công ty được phép dùng cho lượt chính | A100 |
| Ngày chứng từ | Từ 2026-11-01 đến trước 2026-12-01 |
| Năm tài chính / dòng chứng từ | `2026` / `001`, cố định trong fixture |
| Grain fact | Một dòng chứng từ, nhận diện bằng SYS + CLIENT + COMPANY + FISCAL_YEAR + DOCUMENT + ITEM |
| Khóa chiều | SYS + CLIENT + COMPANY + AREA + COST_CENTER |
| Quy tắc mã | Chuỗi Unicode đúng nguyên dạng; không tự đổi hoa/thường, thêm số 0, bỏ khoảng trắng hay áp conversion exit |
| Ngôn ngữ text | `vi`; không tự dùng `en` khi chưa có quy tắc fallback |
| Phân cấp | H_MGMT, phiên bản V1, cây một cha cho mỗi thành viên tại một ngày |
| Ngày chốt phân cấp | 2026-11-30, độc lập với bộ lọc ngày chứng từ |
| Số tiền | AMOUNT là tiền có dấu, theo CURRENCY của từng dòng; không quy đổi |
| Chuỗi tiền đầu vào | Theo `en-US`, dấu chấm thập phân, không có dấu phân nhóm; tối đa hai chữ số lẻ |
| Công bố ngoại lệ | Giữ khóa chưa có tên/nhánh, không xóa fact; báo riêng phần chưa phân loại |
| Giới hạn kết luận | Kiểm tra tính nhất quán của fixture; chưa nghiệm thu một connector hoặc hệ SAP thật |

Hai mã `0010` và `10` được fixture cố ý cho phép như hai chuỗi **khác nhau**. Đây không phải khẳng định về domain, độ dài hoặc conversion exit của trường Cost Center trong SAP chuẩn. Khi làm thật, phải lấy quy tắc biểu diễn nội bộ/ngoại bộ của đúng trường và giao diện, rồi chốt dạng canonical cùng chủ dữ liệu. Không dùng ví dụ này để bác bỏ một quy tắc SAP đã được xác nhận.

## 2. Bộ chứng từ và các bảng mô tả để tự đối chiếu

### 2.1. Fact 12 dòng: đọc nguyên dạng trước khi chuẩn hóa

Các dòng đều có SYS=`SYN`, CLIENT=`100`, FISCAL_YEAR=`2026`, ITEM=`001`. DOCUMENT là chuỗi 16 ký tự của bài học, không phải cam kết độ dài số chứng từ SAP. L01–L10 thuộc lượt chính; L11 khác công ty, L12 khác khoảng ngày. Hai dòng ngoài lượt chính chỉ dùng chứng minh bộ lọc, không được cộng vào chuẩn A100 tháng 11.

Trong các bảng dữ liệu của bài, dấu chấm biểu diễn phần thập phân và không có dấu phân nhóm. Trong phần diễn giải tiếng Việt, số lớn có thể được viết kèm khoảng trắng để dễ đọc.

| ROW_ID | COMPANY | AREA | COST_CENTER | DOCUMENT | POSTING_DATE | CURRENCY | AMOUNT_TEXT |
|---|---|---|---|---|---|---|---:|
| L01 | A100 | CA01 | 0010 | 0090000000000001 | 2026-11-02 | USD | 1250.50 |
| L02 | A100 | CA01 | 0010 | 0090000000000002 | 2026-11-03 | USD | -50.50 |
| L03 | A100 | CA01 | 10 | 0090000000000003 | 2026-11-04 | USD | 300.00 |
| L04 | A100 | CA01 | 0020 | 0090000000000004 | 2026-11-05 | USD | 0.00 |
| L05 | A100 | CA01 | 0030 | 0090000000000005 | 2026-11-06 | EUR | 200.00 |
| L06 | A100 | CA01 | 0030 | 0090000000000006 | 2026-11-07 | EUR | -20.00 |
| L07 | A100 | CA02 | 0010 | 0090000000000007 | 2026-11-08 | USD | 400.00 |
| L08 | A100 | CA01 | 0099 | 0090000000000008 | 2026-11-09 | VND | 1250000.00 |
| L09 | A100 | CA01 | 0040 | 0090000000000009 | 2026-11-10 | VND | 250000.00 |
| L10 | A100 | CA01 | 0040 | 0090000000000010 | 2026-11-11 | VND | -100000.00 |
| L11 | B200 | CA01 | 0010 | 0090000000000011 | 2026-11-12 | USD | 600.00 |
| L12 | A100 | CA01 | 0010 | 0090000000000012 | 2026-10-31 | USD | 25.00 |

**Chuẩn của lượt chính:** 10 dòng, 10 khóa dòng, 10 DOCUMENT khác nhau và 7 thành viên chiều khác nhau theo khóa đầy đủ. Không có tiền NULL. Riêng L04 là giao dịch bằng 0 và vẫn phải được giữ.

| CURRENCY | Số dòng | Tổng dương | Tổng âm | Tổng có dấu | Tổng trị tuyệt đối |
|---|---:|---:|---:|---:|---:|
| USD | 5 | 1950.50 | -50.50 | 1900.00 | 2001.00 |
| EUR | 2 | 200.00 | -20.00 | 180.00 | 220.00 |
| VND | 3 | 1500000.00 | -100000.00 | 1400000.00 | 1600000.00 |

Không có “tổng tiền tất cả đồng tiền”. Phép cộng số học `1900 + 180 + 1400000` cho một con số nhưng không tạo ra đại lượng tiền tệ hợp lệ. Cũng không tính tỷ trọng USD trên con số trộn đó.

### 2.2. Bảng tên: có chủ đích hai mã cùng tên

Tất cả các dòng text dưới đây thuộc SYN/100/A100. Trong fixture, khóa text là SYS + CLIENT + COMPANY + AREA + COST_CENTER + LANG. Text không phụ thuộc thời gian; ngày chốt chỉ áp cho bảng hierarchy ở mục tiếp theo.

| AREA | COST_CENTER | LANG | LABEL |
|---|---|---|---|
| CA01 | 0010 | vi | Kinh doanh |
| CA01 | 0010 | en | Sales |
| CA01 | 10 | vi | Kinh doanh |
| CA01 | 0020 | vi | Hỗ trợ |
| CA01 | 0030 | vi | Dịch vụ |
| CA01 | 0040 | vi | Vận hành |
| CA01 | 0040 | en | Operations |
| CA02 | 0010 | vi | Chi nhánh |

CA01/0099 không có dòng text. Đây là ngoại lệ được biết trước, không có nghĩa fact L08 bị thiếu hoặc có số tiền bằng 0. Có thể hiển thị “Chưa có tên”, nhưng phải giữ khóa CA01/0099 và cờ thiếu tên để không gộp mọi mã chưa dịch thành một thành viên.

Hai thành viên CA01/0010 và CA01/10 cùng có tên “Kinh doanh”. Chúng không được hợp nhất bằng tên. Ngoài ra, CA01/0010 và CA02/0010 có cùng mã cục bộ nhưng khác AREA. Mã cục bộ và nhãn đều không thay được khóa đầy đủ.

### 2.3. Bảng phân cấp: cố định cây và ngày hiệu lực

H_MGMT/V1 có ba node nhóm: ROOT là gốc, SELL và OPS là con trực tiếp của ROOT. Các định danh nhóm nằm trong miền node riêng, không phải mã Cost Center. Mỗi lá dưới đây tham chiếu khóa chiều của A100; hai chiều SYS/CLIENT cũng cố định như trên.

| AREA | COST_CENTER | PARENT_GROUP | VALID_FROM | VALID_TO_EXCL |
|---|---|---|---|---|
| CA01 | 0010 | SELL | 2026-01-01 | 2027-01-01 |
| CA01 | 10 | SELL | 2026-01-01 | 2026-12-01 |
| CA01 | 10 | OPS | 2026-12-01 | 2027-01-01 |
| CA01 | 0020 | OPS | 2026-01-01 | 2027-01-01 |
| CA01 | 0030 | SELL | 2026-01-01 | 2027-01-01 |
| CA02 | 0010 | OPS | 2026-01-01 | 2027-01-01 |
| CA01 | 0040 | OPS | 2026-01-01 | 2027-01-01 |
| CA01 | 0099 | NOT_LOADED | 2026-01-01 | 2027-01-01 |

Quy tắc hiệu lực **riêng của fixture** là `VALID_FROM <= KEY_DATE < VALID_TO_EXCL`. Không sao chép điều kiện này sang một nguồn có ngày kết thúc bao gồm. Hợp đồng ngày của nguồn thật phải được xác minh độc lập.

Tại 2026-11-30, CA01/10 chỉ thuộc SELL. Tại 2026-12-01, nó chỉ thuộc OPS. NOT_LOADED không có trong danh mục nhóm, vì vậy CA01/0099 là lá có tham chiếu cha chưa giải được. Không tự tạo node thật mang tên đó để biến lỗi tải master thành cây hợp lệ.

SAP có các khái niệm phân cấp và ngày tham chiếu theo từng mô hình. [SAP Learning về analytic model](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294) giới thiệu reference date cho các đối tượng phụ thuộc thời gian. Các khoảng và quy tắc cây ở bảng này là thiết kế học tập, không phải cấu hình mặc định của mọi hierarchy SAP.

## 3. Kiểm tra mã: giữ được hình thức chưa chắc giữ được định danh

### 3.1. Đọc kiểu và giá trị ở mọi chặng

Lập bản đồ tối thiểu: giá trị do nguồn trả về → cột trong bước nhập → cột sau chuyển kiểu → cột dùng làm khóa mô hình → cột khi xuất lại. Ở mỗi chặng, kiểm ít nhất các ca sau:

- Mã có số 0 đầu, như `0010`.
- Mã nhìn như số nhưng theo hợp đồng là chuỗi, như `10`.
- Cùng mã cục bộ trong hai AREA.
- DOCUMENT dài và có số 0 đầu.
- Một mã không có tên để phát hiện việc vô tình loại dòng ở bước làm giàu.

Trong fixture, ép COST_CENTER thành số làm `0010` và `10` cùng thành 10. Nếu sau đó đổi về text, cả hai trở thành `"10"`: kiểu đã là text nhưng thông tin ban đầu vẫn mất. Chỉ đổi biểu tượng kiểu dữ liệu ở bước cuối không khôi phục chuỗi nguồn.

Kiểm thử nên so giá trị nguyên dạng và độ dài: `0010` có độ dài 4, `10` có độ dài 2. Tuy nhiên, độ dài bằng nhau không chứng minh mọi ký tự đúng. Với DOCUMENT, cần so toàn chuỗi chứ không chỉ xem đầu/cuối hoặc đếm DISTINCT.

### 3.2. Định dạng `0000` không sửa khóa bị đổi

Giả sử ô đã lưu số 10 rồi được áp custom format `0000`. Người đọc nhìn thấy 0010, nhưng ô vẫn chứa số 10. Nếu dùng ô đó làm đầu vào xuất CSV, lookup hoặc truyền giá trị sang nơi khác, không được coi ảnh hiển thị là bằng chứng đã bảo toàn mã.

[Microsoft về giữ số 0 đầu và số dài](https://support.microsoft.com/en-gb/excel/keeping-leading-zeros-and-large-numbers) phân biệt nhập dưới dạng text với định dạng hiển thị. Cách kiểm trong bài là đọc lại giá trị nền và so với đầu vào, không kết luận từ giao diện.

Nếu nguồn đã mất phân biệt hai chuỗi, không dùng `Text.PadStart` cho tất cả để đoán mã gốc. Trong fixture, việc thêm số 0 cho `10` sẽ tự biến mã hợp lệ CA01/10 thành CA01/0010. Phải nhập lại từ nguồn còn nguyên hoặc dùng bảng ánh xạ được xác nhận; nếu không, đánh dấu không phục hồi được một cách chắc chắn.

### 3.3. Mã dài cần kiểm cả độ chính xác, không chỉ leading zero

Thử thêm hai DOCUMENT tổng hợp độc lập `1234567890123456` và `1234567890123457`, gắn số tiền 1.00 USD và 2.00 USD. Chúng là chuỗi định danh, không phải đại lượng tính toán. Không cộng hai mã hoặc lưu chúng thành số Excel rồi mới chuyển về text.

Excel có giới hạn độ chính xác số; [Microsoft công bố giới hạn 15 chữ số](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits). Vì thế, kiểm kiểu text ngay từ bước nhập và đối chiếu nguyên chuỗi với nguồn. Không khẳng định mọi cặp số 16 chữ số đều luôn hỏng theo cùng một cách ở mọi công cụ: bài kiểm tra là phát hiện mọi thay đổi không được phép trên chính đường nhập đang nghiệm thu.

Hai dòng thử thêm không được cộng vào chuẩn 10 dòng của lượt chính. Nếu cần kiểm chúng, dùng một lượt riêng với kỳ vọng 2 khóa/3.00 USD. Tổng 3.00 vẫn có thể đúng sau khi định danh bị đổi, nên phải so tập khóa và giá trị từng khóa.

### 3.4. Chuẩn hóa chỉ được làm khi có quy tắc nguồn

Một số hệ thống dùng biểu diễn ngoài khác biểu diễn trong; có nơi mã không phân biệt hoa/thường hoặc có quy tắc padding đã được ban hành. Khi ấy cần ghi ba thứ: giá trị gốc, hàm/bảng chuẩn hóa được duyệt và giá trị canonical. Kiểm tra tính một-một hoặc cách xử lý xung đột theo hợp đồng.

Không áp `Trim`, `Upper`, bỏ dấu hoặc loại ký tự “lạ” chỉ vì muốn lookup dễ hơn. Nếu hai đầu vào khác nhau cùng biến thành một mã, phải phân loại đó là tương đương được phép hay va chạm ngoài ý muốn. Cách làm này còn áp dụng cho mã chứa dấu gạch, chữ E hoặc chuỗi giống ngày.

Khóa ghép nên được giữ thành các cột riêng. Nếu cần một cột surrogate để mô hình quan hệ, dùng cách mã hóa tránh mơ hồ và giữ mapping kiểm được. Nối tùy tiện `AREA & COST_CENTER` có thể làm hai cặp khác nhau trùng chuỗi; việc thêm một dấu phân cách cũng chưa đủ nếu dấu đó có thể xuất hiện trong dữ liệu và không được escape.

## 4. Kiểm tra tên: đúng ngôn ngữ và đúng một mô tả cho mỗi khóa

### 4.1. Chốt grain của bảng text trước phép ghép

Bảng text phải được kiểm theo khóa mô tả, không theo LABEL. Với lượt `vi`, mỗi khóa chiều được mô tả tối đa một lần. Việc có thêm tiếng Anh là hợp lệ ở bảng đa ngôn ngữ, nhưng không hợp lệ nếu phép ghép không ràng buộc LANG mà vẫn kỳ vọng một dòng đầu ra cho một dòng fact.

Đối với ca gốc, sau khi chọn `vi` có 6 dòng text, tương ứng 6 khóa chiều; 7 khóa chiều trong fact được bao phủ 6 và thiếu 1. Sáu dòng text không có nghĩa chỉ có sáu fact: L01/L02 cùng dùng một mô tả, L05/L06 cùng dùng một mô tả và L09/L10 cũng vậy.

Theo [SAP Learning về dimension và text](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-multi-dimensional-modeling_fe74a8e9-7337-4bab-852e-3bd943a1f7ad), text có khóa liên quan tới dimension và ngôn ngữ. Điểm cần mang sang kiểm thử là các thành phần khóa, không phải sao chép một tên cột kỹ thuật cho mọi nguồn.

### 4.2. Ghép left join có kiểm số lần khớp

Trước khi bung bảng text đã ghép, đếm số bản ghi khớp cho mỗi khóa fact:

- Bằng 1: có đúng một mô tả cho ngôn ngữ chọn.
- Bằng 0: thiếu mô tả; giữ fact cùng cờ MISSING_TEXT.
- Lớn hơn 1: nhiều mô tả; dừng nghiệm thu phép làm giàu một-một, điều tra khóa, ngôn ngữ và hiệu lực.

Không dùng `First`, `MIN(LABEL)` hoặc xóa duplicate theo LABEL để làm mọi khóa chỉ còn một tên. Những cách ấy không chứng minh tên được chọn là đúng. Nếu có quy tắc ưu tiên text, nó phải được nêu rõ và kiểm riêng khi có hai ứng viên cùng mức ưu tiên.

Với fixture, ghép toàn bộ 8 dòng text mà quên LANG tạo **14 dòng**. USD tăng từ 1900.00 lên 3100.00 do L01/L02 có cả vi/en; VND tăng từ 1400000.00 lên 1550000.00 do L09/L10 bị lặp. EUR vẫn 180.00. Một đồng tiền khớp không chứng minh cả phép ghép đúng.

### 4.3. Cùng tên không có nghĩa cùng thành viên

Nếu một PivotTable chỉ đặt LABEL vào hàng, CA01/0010 và CA01/10 cùng trở thành hàng “Kinh doanh” với 1500.00 USD. Tổng USD toàn báo cáo vẫn 1900.00. Sai ở đây là mất khả năng phân biệt hai thành viên và truy ngược chi phí, không nhất thiết là tổng tiền.

Cách trình bày an toàn là có cột khóa đủ phạm vi và cột LABEL riêng; nhãn ghép để người xem đọc có thể là `CA01 / 0010 — Kinh doanh`. Nhãn trình bày không trở thành khóa mới. Ở mô hình BI, kiểm cả cách tổ chức field và hành vi nhóm của visual, không chỉ việc cột khóa có mặt trong bảng dữ liệu nhưng bị bỏ khỏi quan hệ.

Nếu dùng BW DirectQuery, unique name do BW cung cấp khác với caption mặc định. [Tài liệu Microsoft về BW DirectQuery](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw) mô tả các giới hạn này. Không tách chuỗi unique name bằng quy tắc tự đoán để tạo một business key; phải dùng trường được giao diện hỗ trợ hoặc giữ chính định danh được nguồn cấp cho mục đích đó.

### 4.4. Thiếu tên, chuỗi rỗng và lỗi hiển thị Unicode là ba ca khác nhau

CA01/0099 thiếu dòng text. Một biến thể khác có dòng text nhưng LABEL rỗng. Một biến thể nữa có nhãn bị đọc sai dấu do mã hóa. Cả ba có thể nhìn như “không có tên”, nhưng bằng chứng và bên xử lý khác nhau.

Lưu cờ riêng cho không có bản ghi, có bản ghi nhưng text rỗng và lỗi giải mã/chuyển đổi. Không dùng tên dự phòng để xóa thông tin về tình trạng nguồn. Nếu quy tắc cho phép fallback `vi → en`, vẫn giữ LANG_REQUESTED, LANG_USED và FALLBACK_USED; kiểm để fallback không tạo nhiều ứng viên và không làm đổi khóa hoặc số tiền.

## 5. Kiểm tra phân cấp: kiểm cây, thành viên và ngày chốt trước khi cộng

### 5.1. Danh sách phẳng không chứng minh đã nhận đủ cây

Có mã và tên của mọi lá chưa đủ để phục dựng quan hệ cha–con. Cần thêm định danh hierarchy, phiên bản, root, quan hệ node, ngày hiệu lực và quy tắc cho lá chưa gán. Một nguồn có thể có nhiều hierarchy cho cùng dimension; không trộn các cạnh của hai cây chỉ vì cùng COST_CENTER.

[SAP Help về thêm hierarchy vào dimension](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/218b7e6bd60846dda2f03b789b389cb0.html?locale=en-US&state=PRODUCTION&version=cloud) mô tả quan hệ và yêu cầu khóa/kiểu cột. Ở đường nhập thực tế, phải kiểm connector chuyển được cấu trúc nào. Có cột tên “Level 01” không tự chứng minh đó là một cây tổ chức đã chọn đúng.

Trước khi gắn fact, kiểm:

1. Node identifier có duy nhất trong phạm vi hierarchy/version/ngày không?
2. Parent reference có tìm được node cha, trừ root được phép không?
3. Có self-parent hoặc chu trình không?
4. Có lá khớp nhiều quan hệ hiệu lực không?
5. Toàn bộ thành viên fact cần báo cáo có đường đi hợp lệ hoặc trạng thái ngoại lệ không?
6. Mô hình là cây độc quyền một cha hay cho phép chia sẻ lá/nhiều đường đi?

Điều 6 rất quan trọng. Nếu nguồn cho phép một thành viên xuất hiện dưới nhiều nhánh, không tự coi đó là duplicate cần xóa. Nhưng cũng không cộng mọi nhánh để tạo grand total như các tập không giao nhau. Cần quy tắc tổng hợp hoặc phân bổ riêng được phê duyệt. Fixture của bài cố định cây một cha để phép đối chiếu rõ ràng.

### 5.2. Hai thời điểm khác nhau: ngày chứng từ và ngày cấu trúc

Lượt chính đọc chứng từ tháng 11 và dùng hierarchy tại 30/11. Nếu chỉ đổi KEY_DATE thành 01/12 nhưng vẫn giữ cùng 10 fact tháng 11, tổng phẳng không được thay đổi. Chỉ vị trí CA01/10, tương ứng L03/300.00 USD, chuyển từ SELL sang OPS.

| Phạm vi phân loại | USD tại 2026-11-30 | USD tại 2026-12-01 | Giải thích |
|---|---:|---:|---|
| SELL | 1500.00 | 1200.00 | L03 chuyển ra ở ngày mới |
| OPS | 400.00 | 700.00 | L03 chuyển vào ở ngày mới; L04 bằng 0 vẫn còn |
| Tổng phẳng USD | 1900.00 | 1900.00 | Tập fact và số tiền không đổi |

EUR vẫn thuộc SELL với 180.00 ở cả hai ngày. VND đã giải được nhánh OPS là 150000.00; VND chưa giải cha là 1250000.00. Không dùng “hôm nay” làm ngày mặc định cho một báo cáo lịch sử mà không ghi lại quyết định.

[SAP BW/4HANA về cấu trúc hierarchy phụ thuộc thời gian](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/03eca042bde0c611e10000000a1550b0.html) là ví dụ nguồn để tra hành vi theo ngày. Fixture sử dụng khoảng nửa mở như đã công bố; nguồn có key date từ dữ liệu, biến truy vấn hoặc quy tắc khác phải được kiểm tương ứng.

### 5.3. Orphan không được làm biến mất tiền

CA01/0099 tham chiếu NOT_LOADED, một parent không có trong danh mục nhóm. Nếu inner join fact vào cây hợp lệ, L08 có thể biến mất và tổng VND còn 150000.00. Tổng những nhánh hiển thị nhìn rất sạch, nhưng đã bỏ 1250000.00 VND.

Bảng đối chiếu cần tách hai kết luận:

| Chỉ tiêu tại ngày 30/11 | USD | EUR | VND |
|---|---:|---:|---:|
| Tổng fact phẳng được phép | 1900.00 | 180.00 | 1400000.00 |
| Tổng các lá có đường hợp lệ tới ROOT | 1900.00 | 180.00 | 150000.00 |
| Chưa giải được nhánh | 0.00 | 0.00 | 1250000.00 |
| Phẳng trừ đã giải trừ chưa giải | 0.00 | 0.00 | 0.00 |

Hàng “chưa giải được nhánh” là bucket kiểm soát ngoài cây, không phải node SAP được tạo tự động. Tại giao diện, có thể hiển thị bucket này cùng các nhánh nếu hợp đồng báo cáo cho phép. Nhưng không tuyên bố hierarchy đã đầy đủ. Nếu yêu cầu bắt buộc mọi chi phí có nhánh hợp lệ, ca này chưa đạt điều kiện công bố báo cáo theo tổ chức.

### 5.4. Không cộng subtotal với leaf như các giao dịch độc lập

Một tệp phẳng có thể chứa cả ROOT, SELL, OPS và từng lá với số tiền ở mỗi mức. Đó không còn là bảng fact một dòng chứng từ. Nếu chọn tất cả rồi SUM, cùng tiền có thể bị tính nhiều lần dù không có khóa lá nào trùng.

Yêu cầu trường level/node type hoặc cách phân biệt subtotal mà giao diện hỗ trợ. Chọn đúng lớp dữ liệu cho mỗi phép đối chiếu: leaf với leaf, node với tổng các hậu duệ theo đúng quy tắc, grand total với phạm vi đầy đủ. Không xóa dòng có mã “lạ” theo cảm giác vì đó có thể là node hợp lệ.

Ragged hierarchy có thể tạo mức trống ở công cụ ngoài. Không tự forward-fill mọi ô trống: nhãn trống ở một mức không chắc là thiếu parent, cũng không chắc là thành viên chưa gán. Phải đối chiếu node key và đường đi nguồn; sau đó mới thiết kế cách trình bày.

## 6. Kiểm tra tiền tệ: số, mã tiền và hình thức hiển thị

### 6.1. Giữ cặp amount–currency qua mọi bước

AMOUNT=200.00 và CURRENCY=EUR khác AMOUNT=200.00 và CURRENCY=USD. Một trường amount không kèm currency chỉ đủ dùng nếu metadata và hợp đồng chứng minh toàn phạm vi cùng một đồng tiền. Nếu cột currency được bỏ khỏi nhóm trước khi tổng hợp, không thể suy lại phân bổ USD/EUR/VND từ một grand total.

Trong fixture, ba tổng 1900.00 USD, 180.00 EUR và 1400000.00 VND phải còn tách biệt ở dữ liệu, phép tính và tiêu đề báo cáo. Chỉ đặt định dạng VND cho cả cột không chuyển 1900 USD thành VND. Chọn kiểu `Currency.Type` trong Power Query cũng không tạo một trường mã tiền hay thực hiện chuyển đổi tỷ giá.

Với dữ liệu SAP thật, xác minh tên đại lượng: tiền giao dịch, tiền công ty, tiền tập đoàn hoặc tiền đã quy đổi của query. Không đổi tên “Amount” thành “Doanh thu VND” khi chưa chứng minh ngữ nghĩa và currency đích. Nếu nguồn trả đồng thời nhiều measure tiền, mỗi measure phải có currency liên kết của chính nó.

### 6.2. Giải mã dấu phân cách theo hợp đồng, không theo máy người đọc

Biến thể thử riêng sau đây không phải dữ liệu bổ sung của fixture gốc:

| Văn bản nhận được | Quy ước nguồn | Số kỳ vọng |
|---|---|---:|
| `1,250.50` | en-US, dấu phẩy phân nhóm | 1250.50 |
| `1.250,50` | de-DE, dấu chấm phân nhóm | 1250.50 |
| `1,250` | en-US | 1250 |
| `1,250` | de-DE | 1.250 |

Một chuỗi có thể hợp lệ dưới hai locale nhưng cho hai số khác nhau. Vì vậy, “không có lỗi chuyển kiểu” chưa chứng minh đã đọc đúng. Đổi mọi dấu phẩy thành dấu chấm cũng không giải quyết được phân nhóm, dấu âm, khoảng trắng đặc biệt hoặc tệp trộn chuẩn.

[Microsoft về locale trong Power Query](https://support.microsoft.com/en-us/excel/set-a-locale-or-region-for-data-power-query) giải thích vai trò của locale khi diễn giải văn bản. Trong kiểm thử, khóa locale theo nguồn hoặc từng trường như hợp đồng, không dựa vào ngôn ngữ của giao diện người dùng. Một nguồn có nhiều chuẩn cần chỉ báo chuẩn hoặc quy trình làm sạch có kiểm soát; không đoán riêng từng dòng bằng việc “cách nào parse được thì dùng”.

Có thể thử hai biểu thức độc lập trong một blank query:

```powerquery
[
    US = Number.FromText("1,250.50", "en-US"),
    DE = Number.FromText("1.250,50", "de-DE")
]
```

Cả hai có kỳ vọng 1250.5. Đây là phép thử giải mã số, không phải chuyển EUR sang USD. Tệp có cột number đã được connector gán kiểu số không nên bị chuyển thành text rồi parse lại chỉ để giống ví dụ tệp văn bản.

### 6.3. Scale, precision và định dạng là những hợp đồng riêng

Bộ số gốc chỉ có tối đa hai chữ số lẻ, nằm trong miền nhỏ; ví dụ Power Query bên dưới chọn fixed decimal phù hợp phạm vi đó. Không suy rằng kiểu này phù hợp mọi tiền SAP. Nguồn có nhiều hơn bốn chữ số lẻ, số rất lớn hoặc tính toán trung gian khác phải được thiết kế và kiểm metadata riêng.

[Microsoft mô tả các kiểu số Power Query](https://learn.microsoft.com/en-us/power-query/data-types), trong đó Decimal Number và Fixed Decimal Number có đặc tính khác nhau. Tên “Decimal” ở công cụ ngoài không được tự đồng nhất với `DECIMAL(p,s)` ở HANA. Đối chiếu cả kiểu ở bước nhập, mô hình và nơi xuất/hiển thị; một tầng đúng không bảo đảm tầng sau giữ nguyên.

Để kiểm nhận tiền, cần một dòng âm, một dòng bằng 0, một dòng có phần lẻ, một cận lớn được nghiệp vụ chấp nhận và một ca không hợp lệ. Với mỗi ca, ghi expected amount và trạng thái. Không lấy ô hiển thị hai chữ số làm bằng chứng phần lẻ nguồn đã được bảo toàn.

### 6.4. Không tự nhân 100 hoặc chia 1000 để ép số khớp

Đường đọc SAP có thể phân biệt số nền, formatted value, scale hiển thị hoặc xử lý tiền có số chữ số lẻ khác nhau. Nếu màn hình SAP hiện số “1.9 nghìn” và bảng ngoài trả 1900, trước tiên xác minh hai bên đang hiển thị cùng đại lượng, cùng đồng tiền và đơn vị hiển thị.

Tài liệu [Microsoft về BW connector Implementation 2.0](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details) nêu hành vi số không scale và các hạn chế hiển thị. Không áp quy tắc của connector này cho OData, SQL hoặc một tệp xuất khác. Với JPY/VND hay các currency có cấu hình đặc biệt, cần bằng chứng từ giao diện được dùng và metadata liên quan, không suy bằng tên ISO rồi tự sửa số.

Một phép đổi tiền thực sự phải có amount nguồn, currency nguồn/đích, ngày tỷ giá, loại tỷ giá, hướng/hệ số, quy tắc làm tròn và trạng thái khi thiếu tỷ giá. Bài này không có tỷ giá và không thực hiện đổi tiền. Vì vậy mọi đề nghị “tổng VND sau đổi” đều nằm ngoài hợp đồng, chưa thể tính từ fixture.

## 7. Thực hành Power Query tự chứa: nhận dữ liệu mà không mất dấu gốc

### 7.1. Query thứ nhất: fixture, kiểu tường minh và số kiểm soát

Tạo một blank query tên **ImportFixture** trong môi trường học được phép, không chọn một kết nối SAP có sẵn. Mã chỉ chứa bảng hằng. Trong thực hành nhập tệp thật, bước tự nhận kiểu đã làm hỏng mã phải được loại/sửa từ trước khi mất thông tin, không chỉ thêm `type text` ở cuối.

Query trả một record. Chọn từng mục Rows, ByCurrency, DuplicateLineKeys hoặc ParseProblems để xem bảng tương ứng. Số tiền gốc và ngày gốc vẫn được giữ riêng cho đối chiếu.

```powerquery
let
    Raw = #table(
        type table [ROW_ID=text, SYS=text, CLIENT=text, COMPANY=text,
            AREA=text, COST_CENTER=text, DOCUMENT=text,
            POSTING_DATE=text, CURRENCY=text, AMOUNT_TEXT=text],
        {
            {"L01","SYN","100","A100","CA01","0010","0090000000000001","2026-11-02","USD","1250.50"},
            {"L02","SYN","100","A100","CA01","0010","0090000000000002","2026-11-03","USD","-50.50"},
            {"L03","SYN","100","A100","CA01","10","0090000000000003","2026-11-04","USD","300.00"},
            {"L04","SYN","100","A100","CA01","0020","0090000000000004","2026-11-05","USD","0.00"},
            {"L05","SYN","100","A100","CA01","0030","0090000000000005","2026-11-06","EUR","200.00"},
            {"L06","SYN","100","A100","CA01","0030","0090000000000006","2026-11-07","EUR","-20.00"},
            {"L07","SYN","100","A100","CA02","0010","0090000000000007","2026-11-08","USD","400.00"},
            {"L08","SYN","100","A100","CA01","0099","0090000000000008","2026-11-09","VND","1250000.00"},
            {"L09","SYN","100","A100","CA01","0040","0090000000000009","2026-11-10","VND","250000.00"},
            {"L10","SYN","100","A100","CA01","0040","0090000000000010","2026-11-11","VND","-100000.00"},
            {"L11","SYN","100","B200","CA01","0010","0090000000000011","2026-11-12","USD","600.00"},
            {"L12","SYN","100","A100","CA01","0010","0090000000000012","2026-10-31","USD","25.00"}
        }
    ),
    WithYear = Table.AddColumn(Raw, "FISCAL_YEAR", each "2026", type text),
    WithItem = Table.AddColumn(WithYear, "ITEM", each "001", type text),
    WithDate = Table.AddColumn(WithItem, "POSTED_ON",
        each Date.FromText([POSTING_DATE],
            [Format="yyyy-MM-dd", Culture="en-US"]), type date),
    WithTry = Table.AddColumn(WithDate, "AMOUNT_PARSE",
        each try Currency.From([AMOUNT_TEXT], "en-US")),
    WithState = Table.AddColumn(WithTry, "AMOUNT_STATE", each
        if [AMOUNT_TEXT] = null or [AMOUNT_TEXT] = "" then "MISSING_INPUT"
        else if [AMOUNT_PARSE][HasError] then "PARSE_ERROR"
        else if [AMOUNT_PARSE][Value] = null then "MISSING_INPUT"
        else "OK", type text),
    WithAmount = Table.AddColumn(WithState, "AMOUNT", each
        if [AMOUNT_STATE] = "OK" then [AMOUNT_PARSE][Value] else null,
        Currency.Type),
    Scoped = Table.SelectRows(WithAmount, each [COMPANY] = "A100"
        and [POSTED_ON] >= #date(2026,11,1)
        and [POSTED_ON] < #date(2026,12,1)),
    Problems = Table.SelectRows(Scoped, each [AMOUNT_STATE] <> "OK"),
    KeyCounts = Table.Group(Scoped,
        {"SYS","CLIENT","COMPANY","FISCAL_YEAR","DOCUMENT","ITEM"},
        {{"ROW_COUNT", each Table.RowCount(_), Int64.Type}}),
    Duplicates = Table.SelectRows(KeyCounts, each [ROW_COUNT] <> 1),
    ByCurrency = Table.Group(Scoped, {"CURRENCY"}, {
        {"ROW_COUNT", each Table.RowCount(_), Int64.Type},
        {"KNOWN_COUNT", each List.NonNullCount([AMOUNT]), Int64.Type},
        {"KNOWN_AMOUNT", each List.Sum([AMOUNT]), Currency.Type}
    })
in
    [Rows=Scoped, ByCurrency=ByCurrency,
        DuplicateLineKeys=Duplicates, ParseProblems=Problems]
```

Kỳ vọng: Rows có 10 dòng, DuplicateLineKeys rỗng, ParseProblems rỗng. ByCurrency có đúng ba hàng: USD `5/5/1900`, EUR `2/2/180`, VND `3/3/1400000` theo ROW_COUNT/KNOWN_COUNT/KNOWN_AMOUNT.

KNOWN_AMOUNT là tổng phần có giá trị, **không tự là tổng đã được duyệt**. Nếu thử biến thể một chuỗi tiền sai, Problems phải có dòng đó và KNOWN_COUNT phải nhỏ hơn ROW_COUNT; không nghiệm thu chỉ vì List.Sum vẫn trả số từ các dòng còn lại. Với nguồn thật, kiểm khóa NULL, trường bắt buộc, precision/scale và contract currency trước khi cho phép chạy bước tổng hợp công bố.

Đoạn mã không kiểm mọi quy tắc cú pháp của tiền, độ dài mã hoặc cấu trúc hierarchy. Nó là một phần bằng chứng của bài, không phải một bộ import framework sản xuất. Ngày không hợp lệ được để lỗi rõ ràng, không thay bằng hôm nay; cần sửa hợp đồng hoặc dữ liệu được phép, không tự đoán ngày.

### 7.2. Query thứ hai: giữ đủ khóa khi ghép tên

Tạo blank query **ImportWithText** sau khi có ImportFixture. Nguồn của nó chỉ là record giả lập ở query trước. Tất cả thành phần khóa được đưa vào phép ghép; số lần khớp được đo trước khi mở rộng.

```powerquery
let
    F = ImportFixture[Rows],
    T = #table(
        type table [SYS=text, CLIENT=text, COMPANY=text,
            AREA=text, COST_CENTER=text, LANG=text, LABEL=text],
        {
            {"SYN","100","A100","CA01","0010","vi","Kinh doanh"},
            {"SYN","100","A100","CA01","0010","en","Sales"},
            {"SYN","100","A100","CA01","10","vi","Kinh doanh"},
            {"SYN","100","A100","CA01","0020","vi","Hỗ trợ"},
            {"SYN","100","A100","CA01","0030","vi","Dịch vụ"},
            {"SYN","100","A100","CA01","0040","vi","Vận hành"},
            {"SYN","100","A100","CA01","0040","en","Operations"},
            {"SYN","100","A100","CA02","0010","vi","Chi nhánh"}
        }
    ),
    Vi = Table.SelectRows(T, each [LANG] = "vi"),
    Keys = {"SYS","CLIENT","COMPANY","AREA","COST_CENTER"},
    J = Table.NestedJoin(F, Keys, Vi, Keys, "TEXT_ROWS", JoinKind.LeftOuter),
    C = Table.AddColumn(J, "TEXT_MATCH_COUNT",
        each Table.RowCount([TEXT_ROWS]), Int64.Type),
    S = Table.AddColumn(C, "TEXT_STATE", each
        if [TEXT_MATCH_COUNT] = 0 then "MISSING_TEXT"
        else if [TEXT_MATCH_COUNT] = 1 then "OK"
        else "MULTIPLE_TEXTS", type text),
    Checked = if List.AnyTrue(List.Transform(S[TEXT_MATCH_COUNT], each _ > 1))
        then error "Text key is not unique in the selected language"
        else S,
    Expanded = Table.ExpandTableColumn(Checked, "TEXT_ROWS", {"LABEL"}, {"LABEL"}),
    Missing = Table.SelectRows(Expanded, each [TEXT_STATE] = "MISSING_TEXT")
in
    [Rows=Expanded, MissingTexts=Missing]
```

Kỳ vọng Rows vẫn 10 dòng với ba tổng tiền không đổi. MissingTexts có đúng L08; LABEL của nó NULL, AMOUNT vẫn 1250000.00 VND và khóa vẫn CA01/0099. Trạng thái text không thay thế trạng thái amount.

Nếu chủ đích thêm một dòng vi trùng khóa CA01/0010, query phải báo lỗi trước khi expand. Đây là hành vi bảo vệ giả định một-một, không phải giải pháp sửa master. Người kiểm thử giữ lại khóa trùng cùng số lần khớp và chuyển đúng bên xử lý; không dùng Remove Duplicates để tiếp tục mà không có quy tắc.

### 7.3. Gắn hierarchy chỉ sau kiểm tra bảng cạnh

Trên bản dữ liệu học tập, lọc bảng cạnh theo H_MGMT/V1 và KEY_DATE, kiểm mỗi khóa chiều có đúng một cạnh hiệu lực, rồi kiểm parent có đường tới ROOT. Sau đó left join kết quả phân loại vào Rows, giữ một cột HIERARCHY_STATE.

Kết quả phân loại chi tiết kỳ vọng tại 30/11:

| ROW_ID | AREA / COST_CENTER | Nhóm | HIERARCHY_STATE |
|---|---|---|---|
| L01 | CA01 / 0010 | SELL | RESOLVED |
| L02 | CA01 / 0010 | SELL | RESOLVED |
| L03 | CA01 / 10 | SELL | RESOLVED |
| L04 | CA01 / 0020 | OPS | RESOLVED |
| L05 | CA01 / 0030 | SELL | RESOLVED |
| L06 | CA01 / 0030 | SELL | RESOLVED |
| L07 | CA02 / 0010 | OPS | RESOLVED |
| L08 | CA01 / 0099 | `NULL` | MISSING_PARENT |
| L09 | CA01 / 0040 | OPS | RESOLVED |
| L10 | CA01 / 0040 | OPS | RESOLVED |

Không tự chuyển MISSING_PARENT thành OPS. Trước khi dùng cây lớn, kiểm cả chu trình và giới hạn độ sâu theo công cụ; một join cha một lần chỉ chứng minh cha trực tiếp có mặt, chưa chứng minh đi được tới root. Khi một cạnh lỗi, không dùng tổng tiền khớp để bỏ qua cấu trúc lỗi.

## 8. Sản phẩm mẫu: hồ sơ nghiệm thu một lượt nhập đầu-cuối

### 8.1. Luồng kiểm chứng và điểm dừng

```mermaid
flowchart TD
    A["Chốt nguồn, snapshot, quyền và grain"] --> B["Giữ mã và giá trị thô"]
    B --> C["Kiểm kiểu, khóa và parse tiền"]
    C --> D["Chọn text đúng ngôn ngữ và đo số lần khớp"]
    D --> E["Kiểm cây, ngày chốt và đường về root"]
    E --> F["Giữ amount cùng currency tại từng mức"]
    F --> G["So khóa hai chiều, số tiền và phân bổ"]
    G --> H{"Đủ điều kiện công bố?"}
    H -->|"Đủ"| I["Lưu hồ sơ đúng phạm vi đã kiểm"]
    H -->|"Chưa đủ"| J["Giữ ngoại lệ, không sửa số để làm đẹp"]
```

### 8.2. Hồ sơ đã điền của fixture gốc

| Thành phần | Kết quả kỳ vọng |
|---|---|
| Phạm vi | IMP-SEM-06/S1, SYN/100/A100, ngày tháng 11, vi, H_MGMT/V1 tại 30/11 |
| Độ phủ fact | L01–L10, mỗi khóa đúng một lần; không có L11/L12 |
| Định danh chiều | 7 thành viên, giữ phân biệt CA01/0010 với CA01/10 và CA02/0010 |
| Tiền | USD 1900.00; EUR 180.00; VND 1400000.00; không tổng trộn |
| Tên | 9 dòng có đúng một text vi; L08 thiếu text; không nhân dòng |
| Cây | 9 dòng giải được đường tới ROOT; L08 thiếu parent |
| Phân bổ | SELL: USD 1500.00/EUR 180.00; OPS: USD 400.00/VND 150000.00; chưa giải: VND 1250000.00 |
| Quyết định | Phần bảo toàn fact và money có chuẩn tính được; điều kiện “mọi dòng có text và nhánh” chưa đạt |
| Điều chưa chứng minh | Chưa thực thi M trên Excel/Power BI, chưa xác nhận phiên bản/connector hoặc quyền một hệ SAP thật |

Ba quyết định thiết kế phải giải thích được:

1. **Khóa gốc đi cùng nhãn, không bị thay thế bởi nhãn:** giữ được hai thành viên “Kinh doanh” và đường truy vết L01–L03 dù người xem đổi ngôn ngữ.
2. **Làm giàu phải bảo toàn fact và công bố ngoại lệ:** left join có kiểm số lần khớp giữ L08, còn text/hierarchy lỗi được báo riêng; không làm sạch bằng cách loại dòng khó.
3. **Tách ngày cấu trúc và đơn vị tiền khỏi định dạng:** đổi KEY_DATE có thể chuyển phân bổ 300 USD, nhưng không thay tập chứng từ; đổi nhãn currency không được tạo phép đổi tiền.

Nếu người dùng báo cáo bắt buộc không có khoản chưa phân loại, quyết định là **chưa công bố báo cáo theo nhánh**, dù tổng phẳng đã khớp. Có thể bàn giao bảng phẳng kèm ngoại lệ nếu hợp đồng cho phép, nhưng không tự đổi điều kiện chấp nhận để gọi lượt nhập đạt hoàn toàn.

**Tiêu chí chấp nhận đầu-cuối:** Hai query M ở mục 7, bảng phân loại 7.3 và hồ sơ đã điền 8.2 tạo thành sản phẩm có thể đối chiếu của ca này. Các kết quả sau là kỳ vọng tính từ dữ liệu tổng hợp, không phải nhật ký thực thi Excel hoặc SAP.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Kết quả bắt buộc và quyết định (Then) |
|---|---|---|
| IMP-SEM-06/S1, A100 tháng 11, vi, H_MGMT/V1 tại 30/11 | So khóa trước/sau nhập, làm giàu text và gắn kết quả phân loại | Đúng L01–L10, mỗi khóa một lần, 7 thành viên; ba tổng 1900 USD/180 EUR/1400000 VND không đổi. Giữ L08 với hai cờ thiếu text và thiếu parent, chưa ghi báo cáo tổ chức đầy đủ đạt |
| Cùng fact và số tiền, chỉ đổi KEY_DATE thành 01/12 | So từng thành viên và phân bổ trước/sau | Chỉ L03/300 USD chuyển SELL→OPS; USD SELL/OPS là 1200/700, tổng phẳng vẫn 1900; VND chưa giải vẫn 1250000. Không đổi kỳ chứng từ để làm hai bên giống nhau |
| Biến thể độc lập TX-02 bỏ LANG hoặc TX-03 bỏ AREA | Đo số khớp trước expand rồi so khóa và tiền | Phát hiện lần lượt 14/13 dòng cùng các tổng sai ở bảng ca dưới đây; dừng nghiệm thu quan hệ một-một. Không chữa bằng DISTINCT, tên đầu tiên hoặc chia tổng |
| Biến thể độc lập CU-03 làm L03 không parse được | Kiểm raw/state, số có tiền và tổng phần biết | Giữ đủ 10 khóa nhưng chỉ 4/5 amount USD hợp lệ, phần biết 1600 USD; giữ ParseProblems/L03 và chặn công bố tổng USD đầy đủ. Không thay lỗi bằng 0 |

Khi có môi trường học được phép, bổ sung kết quả thực tế, phiên bản ứng dụng/connector, tham số và người xác nhận vào hồ sơ; chỉ khi đã so đủ các cổng mới kết luận đạt cho đúng phạm vi đó. Phần chưa chạy vẫn phải ghi chưa chạy, không được suy runtime PASS từ phép tính fixture.

### 8.3. Các ca đối chiếu độc lập trước khi chấp nhận

Mỗi hàng sau bắt đầu lại từ fixture gốc, trừ khi mô tả nói rõ. Không cộng dồn những sửa đổi làm thay phạm vi rồi so với chuẩn ban đầu.

| Ca | Thay đổi hoặc thao tác | Kết quả cần chứng minh |
|---|---|---|
| ID-01 | Nhập mã dưới dạng text ngay từ đầu | 0010 và 10 còn khác nhau; 7 khóa chiều |
| ID-02 | Ép COST_CENTER về số rồi về text trong bản thử | Va chạm CA01/0010–CA01/10 được phát hiện; không nghiệm thu định danh dù tiền có thể còn khớp |
| ID-03 | Chỉ đổi hiển thị ô thành 0000 | Không được coi là phục hồi mã; so giá trị nền với nguồn |
| TX-01 | Ghép đủ khóa và LANG=vi | 10 dòng, một text thiếu, tiền ba loại không đổi |
| TX-02 | Bỏ LANG khi ghép | 14 dòng; USD 3100, EUR 180, VND 1550000; bị từ chối |
| TX-03 | Lọc vi nhưng bỏ AREA khỏi khóa join | 13 dòng; USD 3500, EUR 180, VND 1400000; bị từ chối |
| TX-04 | Group chỉ theo LABEL | “Kinh doanh” gộp hai mã thành 1500 USD; tổng đúng chưa đủ chấp nhận |
| HR-01 | Dùng KEY_DATE=01/12, không đổi ngày fact | SELL/OPS USD thành 1200/700; tổng phẳng USD vẫn 1900 |
| HR-02 | Inner join vào cây hợp lệ | Mất L08; VND chỉ còn 150000, thiếu 1250000; bị từ chối |
| HR-03 | Thêm một cạnh thứ hai hiệu lực cho CA01/10 | Kiểm nhiều cha phải thất bại trước khi gắn fact; không SUM hai bản sao |
| CU-01 | Đặt định dạng VND cho mọi dòng | Không có phép đổi tiền; ba mã tiền gốc vẫn phải còn |
| CU-02 | Đọc hai chuỗi 1,250.50/en-US và 1.250,50/de-DE | Cùng giá trị 1250.50; kiểm locale tường minh |
| CU-03 | Thay AMOUNT_TEXT của L03 bằng chuỗi không hợp lệ | ParseProblems giữ L03; không công bố tổng đầy đủ USD từ phần còn biết |
| RC-01 | Loại L04 vì tiền bằng 0 | Tiền USD vẫn 1900 nhưng chỉ 9 dòng; độ phủ không đạt |
| RC-02 | Cùng amount/khóa nhưng thay nhãn vi sang nhãn en hợp lệ trong lượt riêng | Tiền và khóa không đổi; ghi thay đổi ngôn ngữ chứ không kết luận đổi tổ chức |

Ở TX-03, các fact có mã 0010 gồm L01/L02 thuộc CA01 và L07 thuộc CA02. Khi bỏ AREA, mỗi dòng khớp hai mô tả vi nên tăng thêm ba dòng và 1600 USD. Hai loại tiền còn lại vẫn khớp. Đây là phép giải thích bằng khóa cụ thể, mạnh hơn kết luận “có vẻ bị nhân đôi”.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hành động đúng |
|---|---|---|
| Ô hiện 0010 nhưng lookup khác nguồn | Định dạng hiển thị đang che số 10 hoặc bước trước đã bỏ số 0 | Xem giá trị nền/từng bước; nhập lại từ bản còn nguyên nếu đã mất thông tin |
| Hai bộ phận cùng tên thành một hàng | Visual/quan hệ dùng LABEL thay khóa, gộp hai identity dù tổng còn đúng | Giữ đủ khóa, kiểm drill-down theo mã và đổi nhãn mà không đổi identity |
| Chọn tiếng Việt nhưng tiền tăng | Lọc text sau khi đã nhân dòng hoặc thiếu LANG; các bản sao làm sai số tiền | Đo match count trước expand, kiểm khóa text trong ngôn ngữ chọn |
| Cùng 0010 bị gán sang chi nhánh khác | Thiếu AREA hoặc phạm vi nguồn trong join; cùng mã cục bộ khớp cả hai chiều | Kiểm đầy đủ khóa và tập khóa đầu ra; không chỉ sửa tên hiển thị |
| Tổng phẳng đúng nhưng nhánh khác SAP | Khác hierarchy/version/key date hoặc quy tắc shared node làm đổi phân bổ mà không đổi tiền phẳng | Khóa ngữ cảnh cây, đối chiếu lá chuyển nhánh và đường đi |
| VND giảm mạnh sau khi thêm hierarchy | Orphan bị inner join loại | Anti-join tập khóa để tìm L08, giữ bucket ngoại lệ ngoài cây |
| Node lớn gấp nhiều lần tổng fact | Nhập cả subtotal và leaf hoặc nhiều đường đi cho một lá | Tách grain/node type; áp quy tắc tổng hợp đúng thay vì chia tổng theo hệ số |
| Số thập phân nhìn hợp lệ nhưng lệch 1000 lần | Locale hoặc scale hiển thị khác hợp đồng | So raw text/typed value/currency/format và metadata từng đường đọc |
| Mọi tiền có ký hiệu VND | Format hoặc kiểu số bị hiểu là chuyển đổi currency | Giữ mã tiền; chỉ tính tiền đích khi có quy tắc/tỷ giá được duyệt |
| Số dòng bằng chuẩn nhưng một khóa mất, khóa khác lặp | Chỉ dùng COUNT và tổng để nghiệm thu | Kiểm duy nhất trước, so tập khóa hai chiều và tiền từng khóa |
| Parse lỗi biến mất, tổng vẫn có số | Replace Errors/NULL=0 làm mất tình trạng dữ liệu | Giữ raw/state và tổng phần biết; chặn công bố khi thiếu đầu vào bắt buộc |
| Kết quả Desktop khác lượt refresh khác | Khác snapshot, phiên bản, locale, identity hoặc metadata cache làm hai lượt không còn cùng ngữ cảnh | Thu ngữ cảnh hai lượt, so cùng phạm vi được phép; không mở rộng quyền để ép số giống |

Không bắt đầu bằng việc sửa mọi lớp cùng lúc. Trước hết xác nhận phạm vi/khóa; tiếp đến kiểu và tiền; sau đó thêm text rồi hierarchy, mỗi bước có số kiểm soát riêng. Nếu lỗi xuất hiện ngay sau một bước, giữ cả kết quả trước/sau và tìm khóa cụ thể làm thay đổi thay vì thử hàng loạt tùy chọn.

## Bài thực hành

### Bài 1. Mã giống số và một tổng không phát hiện được lỗi

Trên L01–L10, một người chuyển COST_CENTER thành số. Hãy chỉ ra những thành viên nào có thể mất phân biệt, số thành viên chiều còn lại nếu các cột phạm vi khác giữ nguyên và vì sao tổng ba currency vẫn có thể không thay đổi. Có thể phục hồi bằng format 0000 không?

<details>
<summary>Tự đối chiếu Bài 1</summary>

CA01/0010 và CA01/10 cùng thành CA01/10 trong biểu diễn số. Bảy thành viên chiều giảm còn sáu nếu vẫn giữ AREA và các thành phần khác; CA02/0010 vẫn khác nhờ AREA. Nếu chỉ đổi kiểu, chưa join/group làm nhân hoặc mất fact, tổng USD/EUR/VND vẫn 1900/180/1400000. Định dạng 0000 không khôi phục việc dòng nào ban đầu là 0010 và dòng nào là 10. Phải quay về bản raw còn nguyên hoặc mapping được xác nhận; không đoán cả hai cùng là 0010.

</details>

### Bài 2. Bỏ ngôn ngữ và bỏ AREA có cùng hậu quả không?

Tính số dòng và tổng theo currency cho TX-02 và TX-03. Nêu chính các fact tạo phần tăng. Vì sao chỉ kiểm EUR là một phép nghiệm thu yếu?

<details>
<summary>Tự đối chiếu Bài 2</summary>

TX-02: L01/L02 mỗi dòng có hai text vi/en và L09/L10 cũng vậy, thêm bốn dòng; kết quả 14 dòng. USD tăng 1200 lên 3100, VND tăng 150000 lên 1550000, EUR giữ 180. TX-03: sau lọc vi, chỉ các mã 0010 ở L01/L02/L07 khớp hai AREA, thêm ba dòng; USD tăng 1600 lên 3500, EUR/VND giữ 180/1400000. Hai lỗi có đường gây nhân khác nhau. EUR không đi qua các khóa lỗi nên khớp cả hai lần, không chứng minh tính đúng của phép ghép.

</details>

### Bài 3. Chọn ngày phân cấp mà không đổi kỳ chứng từ

Giữ bộ fact tháng 11 và chỉ đổi ngày chốt hierarchy từ 30/11 sang 01/12. Tính USD ở SELL và OPS trước/sau; nêu phần VND còn ngoài cây hợp lệ. Một người dùng tổng cây đã giải bằng tổng dữ liệu và báo “không còn ngoại lệ” có đúng không?

<details>
<summary>Tự đối chiếu Bài 3</summary>

SELL/OPS USD lần lượt 1500/400 ở 30/11 và 1200/700 ở 01/12. Chỉ L03/300 USD chuyển nhánh. Tổng phẳng USD giữ 1900; EUR 180 vẫn SELL. VND của OPS hợp lệ là 150000, còn 1250000 của L08 chưa có đường tới ROOT. Không được coi tổng lá đã giải là tổng fact đầy đủ, cũng không tạo parent giả để xóa ngoại lệ. Nếu cần báo cáo tổ chức đầy đủ, điều kiện này chưa đạt.

</details>

### Bài 4. Hai nhãn tiền và một chuỗi mơ hồ

Một file có `1,250` nhưng không có locale nguồn. Người A đọc 1250, người B đọc 1.25; cả hai không gặp lỗi parse. Có thể chọn số trông hợp lý hơn không? Nếu cột được định dạng VND, điều đó có giải quyết được bất đồng không?

<details>
<summary>Tự đối chiếu Bài 4</summary>

Không. Cần hợp đồng locale/kiểu của nguồn hoặc bản số được nguồn xác nhận. Chuỗi này có thể là phân nhóm en-US hoặc thập phân de-DE, nên parse thành công không đủ xác định ý nghĩa. Định dạng VND chỉ làm thay cách hiển thị, không xác định dấu phân cách nguồn, không bổ sung currency gốc và không đổi tỷ giá. Lượt nhập chưa đủ dữ kiện phải giữ ngoại lệ thay vì dùng cảm giác để chọn.

</details>

### Bài 5. Mất dòng bằng 0 và thiếu amount

Xét riêng hai biến thể: (a) bỏ L04; (b) giữ đủ dòng nhưng thay AMOUNT_TEXT của L03 bằng một chuỗi không đọc được. Nêu số dòng, tổng phần tiền USD biết được và lý do mỗi biến thể không đạt. Không cộng dồn hai biến thể.

<details>
<summary>Tự đối chiếu Bài 5</summary>

(a) Còn 9 dòng toàn phạm vi, USD còn 4 dòng nhưng tổng vẫn 1900. Thiếu khóa L04 nên không đạt độ phủ, dù tổng tiền đúng. (b) Vẫn có 10 dòng và 5 dòng USD, nhưng chỉ 4 amount USD hợp lệ. Tổng phần biết USD là 1600, L03 phải nằm trong ParseProblems và tổng đầy đủ chưa được phép công bố. Không thay lỗi bằng 0, không coi 1600 là tổng USD đã nghiệm thu. EUR/VND không đổi trong cả hai biến thể.

</details>

### Bài 6. Viết kết luận không vượt bằng chứng

Nhóm đã tính lại fixture và có bảng tiền khớp; M chưa được chạy trong Excel, còn thiếu text và parent của CA01/0099. Hãy viết một kết luận ngắn, nêu điều đã biết, điều chưa đạt và bước tiếp theo mà không yêu cầu sửa quyền hoặc số tiền nguồn.

<details>
<summary>Tự đối chiếu Bài 6</summary>

Một cách viết: “Bộ số tham chiếu của IMP-SEM-06/S1 giữ 10 khóa, tổng 1900 USD/180 EUR/1400000 VND. CA01/0099 vẫn có 1250000 VND nhưng thiếu text vi và parent hợp lệ; chưa đạt điều kiện báo cáo theo tổ chức đầy đủ. Cần chạy các query trên môi trường học được phép, lưu kết quả thực tế và chuyển ngoại lệ master cho bên phụ trách; chưa có bằng chứng nghiệm thu Excel/connector/SAP runtime.” Không sửa số tiền hoặc tự đặt CA01/0099 vào OPS để bảng trông hoàn chỉnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tập kết quả BW đã làm phẳng có 10 dòng chưa tự chứng minh có 10 dòng chứng từ nguồn?
2. Có cột key trong bảng dữ liệu nhưng visual chỉ group theo LABEL đã đủ giữ định danh chưa?
3. TEXT_MATCH_COUNT bằng 0 và LABEL bằng chuỗi rỗng có chứng minh cùng một loại lỗi không?
4. Kiểm parent trực tiếp tồn tại đã đủ chứng minh một lá đi được tới ROOT chưa?
5. Có thể lấy ngày chứng từ thay KEY_DATE của hierarchy trong mọi báo cáo lịch sử không?
6. Kiểu Currency.Type hoặc chuỗi đã parse thành công có tự xác định currency và chứng minh số đã được đọc đúng không?
7. Khi kết quả khác nhau giữa hai tài khoản hoặc hai lượt refresh, vì sao chưa nên sửa mapping hay mở quyền ngay?

<details>
<summary>Gợi ý trả lời tự kiểm tra 1–7</summary>

1. **Không, phải biết grain của đầu ra.** BW có thể tổng hợp tại tổ hợp characteristic/property đã chọn trước khi trả dữ liệu. Mười hàng nhóm không đồng nghĩa mười item; cần đầu ra chi tiết được phép hoặc bằng chứng truy vết đúng cấp để kết luận về chứng từ.
2. **Chưa đủ.** Nếu visual hoặc quan hệ không dùng key thì hai thành viên khác nhau có thể bị gộp bởi caption, như hai mã cùng tên Kinh doanh. Cần kiểm đường quan hệ và drill-down thực tế, không chỉ sự tồn tại của cột.
3. **Không.** Match count 0 là không có bản ghi text khớp; một dòng khớp với LABEL rỗng là thiếu nội dung mô tả. Giữ hai trạng thái riêng để tìm đúng vấn đề về độ phủ khóa hoặc chất lượng text.
4. **Chưa.** Một parent có thể tự tham chiếu, nằm trong chu trình hoặc dẫn tới một nhánh không có root; còn có thể trùng cạnh hiệu lực. Kiểm đường đi đầy đủ, tính duy nhất và quy tắc cây, không coi một phép join thành công là chứng nhận cấu trúc.
5. **Không.** Ngày chọn fact và ngày chọn cấu trúc trả lời hai câu hỏi khác nhau. Báo cáo có thể dùng cấu trúc tại ngày chốt hoặc quy tắc theo ngày của từng dòng; phải theo hợp đồng, không tự thay một ngày bằng ngày kia.
6. **Không.** Kiểu số không mang mã USD/EUR hay thực hiện tỷ giá; parse thành công cũng có thể dùng sai locale. Đối chiếu raw, typed value, currency, miền số và số kỳ vọng độc lập trước khi chấp nhận.
7. **Vì hai bên có thể khác snapshot, phiên bản, locale, metadata hoặc phạm vi được cấp.** Chốt lại điều kiện và identity, so tập khóa trong phạm vi được phép rồi mới khoanh vùng logic. Không dùng tài khoản rộng hơn hay sửa quyền để ép số giống nhau.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng đối tượng, interface/connector, mode, version, snapshot và phạm vi quyền của lượt nhập.
- [ ] Grain và khóa đầy đủ được giữ; 10 khóa L01–L10 hiện diện mỗi khóa một lần, không có L11/L12.
- [ ] Mã 0010, 10 và DOCUMENT dài được so nguyên chuỗi từ đầu vào tới đầu ra; định dạng 0000 không được coi là phục hồi mã.
- [ ] Bảy thành viên chiều vẫn phân biệt bằng đủ phạm vi, không gộp CA01/0010, CA01/10 và CA02/0010 theo caption.
- [ ] Text được lọc vi và kiểm số khớp trước expand; L08 thiếu text còn nguyên, ca bỏ LANG/AREA bị từ chối.
- [ ] H_MGMT/V1, ngày chốt và quy tắc khoảng hiệu lực được ghi; duy nhất cạnh, parent, chu trình và đường về root đều được xét.
- [ ] L08/1250000 VND giữ MISSING_PARENT ngoài cây; chưa tuyên bố báo cáo tổ chức đầy đủ hoặc tự gán nó vào OPS.
- [ ] Ca đổi KEY_DATE chỉ chuyển L03/300 USD, không đổi tập fact; SELL/OPS trước–sau khớp 1500/400 và 1200/700 USD.
- [ ] USD/EUR/VND tách riêng; số dòng và tổng có dấu/trị tuyệt đối khớp bảng chuẩn, không cộng subtotal với leaf.
- [ ] Locale, kiểu số, precision/scale và định dạng được xác minh riêng; không nhân/chia hệ số hoặc đổi nhãn thay cho chuyển tiền.
- [ ] Ca mất dòng 0 và parse lỗi có kiểm khóa, KNOWN_COUNT và trạng thái; không thay lỗi bằng 0 hay công bố phần biết như tổng đủ.
- [ ] Hồ sơ tách kỳ vọng tính toán khỏi observed/runtime, lưu ngoại lệ và điều kiện thử lại; chưa chạy thì chưa ghi Excel/SAP PASS.

## 9. Kết luận cần mang sang lượt nhập tiếp theo

Một lượt nhập giữ ngữ nghĩa phải giữ được **khóa để truy vết, tên để đọc, cây để phân loại và đơn vị để hiểu số**. Không lớp nào thay thế lớp khác: text đúng không chứng minh khóa đúng; tổng phẳng đúng không chứng minh hierarchy đúng; currency format đẹp không chứng minh amount đã được đọc hoặc quy đổi đúng.

Với IMP-SEM-06, điểm mấu chốt không chỉ là ba tổng tiền. Bạn phải giải thích được vì sao có bảy thành viên chiều dù có hai tên “Kinh doanh”, vì sao L08 vẫn đóng góp 1250000 VND khi chưa giải được parent và vì sao thay ngày hierarchy chỉ chuyển 300 USD giữa hai nhánh. Những bằng chứng đó giúp khoanh vùng lỗi trước khi báo cáo được sử dụng để ra quyết định.

Khi chuyển sang nguồn thật, chốt lại phiên bản, interface, grain, key, ngôn ngữ, ngày tham chiếu, currency, locale và phạm vi quyền. Chỉ dùng dữ liệu được phép; không lấy tài khoản rộng hơn hoặc một màn hình SAP khác ngữ cảnh làm chuẩn thay cho hồ sơ đối chiếu cùng điều kiện.

## Tài liệu tham khảo

Các nguồn sau là tài liệu SAP/Microsoft chính thức dùng để kiểm tra hành vi sản phẩm. Fixture, mã tổ chức, hợp đồng, phép tính và điều kiện chấp nhận là nội dung học tập tự xây dựng. Chọn đúng sản phẩm/phiên bản và chế độ của hệ thống đang dùng; không suy các tính năng BW Import sang BW DirectQuery hoặc một đường SQL khác.

1. [Microsoft Support — Keeping leading zeros and large numbers](https://support.microsoft.com/en-gb/excel/keeping-leading-zeros-and-large-numbers): phân biệt bảo toàn text và định dạng số trong Excel.
2. [Microsoft Support — Excel specifications and limits](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits): giới hạn độ chính xác số của Excel.
3. [Microsoft Learn — Data types in Power Query](https://learn.microsoft.com/en-us/power-query/data-types): kiểu dữ liệu, nhận kiểu tự động và đặc tính các kiểu số.
4. [Microsoft Support — Set a locale or region for data](https://support.microsoft.com/en-us/excel/set-a-locale-or-region-for-data-power-query): locale khi diễn giải dữ liệu nhập.
5. [Microsoft Learn — Navigate the query objects, SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects): lựa chọn key/text/hierarchy/measure properties theo chế độ và cấp tổng hợp đầu ra.
6. [Microsoft Learn — Implementation details, SAP BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): Implementation 2.0, số không scale và các khác biệt của giao diện.
7. [Microsoft Learn — DirectQuery and SAP BW in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw): giới hạn key/text, unique name và các khác biệt hiển thị/phân cấp.
8. [SAP Learning — Working with Views for Multi-Dimensional Modeling](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-multi-dimensional-modeling_fe74a8e9-7337-4bab-852e-3bd943a1f7ad): dimension, compound key, text và hierarchy trong Datasphere.
9. [SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294): ngữ cảnh phân tích và ngày tham chiếu cho dữ liệu phụ thuộc thời gian.
10. [SAP Help — Add a Hierarchy to a Dimension](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/218b7e6bd60846dda2f03b789b389cb0.html?locale=en-US&state=PRODUCTION&version=cloud): định nghĩa quan hệ hierarchy và ràng buộc cột trong Datasphere.
11. [SAP Help — Time-Dependent Hierarchy Structures in the Query](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/03eca042bde0c611e10000000a1550b0.html): ví dụ phân tích cấu trúc hierarchy theo thời gian trong BW/4HANA.
