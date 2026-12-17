# Phát hiện trùng khách hàng, nhà cung cấp hoặc vật tư

## 1. Vì sao dữ liệu trùng gây rủi ro trong ERP?

Trong quá trình vận hành, một khách hàng có thể được tạo ở CRM trước khi có giao dịch bán; sau đó kế toán tạo thêm hồ sơ khách hàng trong ERP để lập hóa đơn. Một nhà cung cấp có thể gửi hồ sơ qua email, được Procurement nhập vào hệ thống mua sắm rồi AP lại tạo một mã khác. Một vật tư có thể được đặt tên theo quy cách ở PIM, theo mã nội bộ ở ERP và theo barcode ở WMS. Nếu không có cơ chế phát hiện trùng, cùng một thực thể có thể tồn tại dưới nhiều mã và nhiều cách viết.

**Bản ghi trùng (duplicate record)** là hai hoặc nhiều bản ghi thực chất mô tả cùng một thực thể nghiệp vụ trong phạm vi quản lý đã xác định. Phát hiện trùng là quá trình tìm các bản ghi có khả năng cùng thực thể, đánh giá bằng chứng và quyết định giữ riêng, liên kết hoặc hợp nhất theo thẩm quyền.

Trong dịch vụ **ERP_IMPLEMENTATION**, phát hiện trùng là một phần của profiling, cleansing, mapping và migration dữ liệu. Chất lượng định danh ảnh hưởng trực tiếp đến đơn hàng, công nợ, mua hàng, tồn kho, định khoản, báo cáo và kiểm soát thanh toán. Nếu merge sai, doanh nghiệp có thể gộp hai pháp nhân khác nhau, gộp hai vật tư khác quy cách hoặc chuyển giao dịch lịch sử sang sai đối tượng.

Mục tiêu không phải là làm cho số lượng bản ghi ít nhất có thể. Mục tiêu là **mỗi thực thể được nhận diện đúng, các vai trò và quan hệ cần thiết vẫn được giữ, bản ghi có thể truy nguyên, và giao dịch mới không tiếp tục tạo thêm bản sao**.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt duplicate, near-duplicate, bản ghi liên quan và các đối tượng hợp lệ có thông tin giống nhau.
- Xác định phạm vi so khớp và định danh phù hợp cho khách hàng, nhà cung cấp và vật tư.
- Chuẩn hóa dữ liệu trước khi matching mà không làm mất ý nghĩa nghiệp vụ.
- Kết hợp exact matching, deterministic rules, fuzzy matching và candidate generation.
- Chọn điểm số và ngưỡng theo mức rủi ro, xử lý false positive và false negative.
- Thiết kế quy trình review, merge, survivorship, mapping, unmerge và audit trail.
- Đánh giá chất lượng phát hiện trùng bằng dữ liệu kiểm thử và KPI vận hành.

## 2. Phân biệt trùng với giống nhau hoặc có quan hệ

Không phải hai bản ghi có tên giống nhau đều là một thực thể. Trước khi chạy thuật toán, cần định nghĩa rõ **đối tượng nào được coi là cùng một thực thể**.

| Tình huống | Có phải duplicate? | Cách xử lý gợi ý |
|---|---|---|
| Cùng pháp nhân khách hàng, khác cách viết tên và mã hệ thống | Có thể là duplicate | So khớp định danh pháp lý, xác minh rồi liên kết/merge |
| Công ty mẹ và công ty con cùng thương hiệu nhưng mã số thuế khác | Không phải cùng pháp nhân | Giữ riêng, liên kết parent-child |
| Một khách hàng có nhiều địa chỉ ship-to | Không phải duplicate customer | Giữ một khách hàng pháp lý và nhiều địa điểm giao |
| Một pháp nhân vừa mua vừa bán cho doanh nghiệp | Không nhất thiết là hai thực thể | Có thể dùng một Party ID với hai vai trò Customer và Supplier |
| Hai nhà cung cấp tên gần giống nhưng khác pháp nhân | Không phải duplicate chỉ vì tên | Kiểm tra mã số thuế, đăng ký và bằng chứng |
| Cùng một nhà sản xuất, hai vật tư khác kích thước/đơn vị đóng gói | Không phải duplicate | Giữ SKU/material riêng và quan hệ variant/packaging |
| Hai mã vật tư cùng GTIN nhưng mô tả khác do nhập liệu | Có khả năng duplicate | Xác minh GTIN, quy cách, chủ sở hữu mã và trạng thái |
| Hai tài khoản GL có tên gần giống nhưng bản chất/hierarchy khác | Không tự động là duplicate | Finance xác minh ý nghĩa, ledger, pháp nhân và giao dịch |

### 2.1. Các khái niệm cần tách biệt

- **Exact duplicate:** bản ghi trùng theo một hoặc nhiều khóa xác định, ví dụ cùng Global ID hoặc cùng mã định danh có thẩm quyền.
- **Near-duplicate:** dữ liệu có sai khác nhỏ do viết tắt, lỗi gõ, dấu, định dạng, địa chỉ hoặc nguồn hệ thống.
- **Related record:** có quan hệ nhưng không phải cùng thực thể, ví dụ công ty mẹ/con, bill-to/ship-to hoặc sản phẩm/biến thể.
- **Alias/alternate ID:** mã khác nhau nhưng đã được xác nhận cùng trỏ đến một thực thể.
- **Cross-reference:** quan hệ mapping giữa mã nguồn và mã đích, có thể là một-một, nhiều-một hoặc một-nhiều tùy quy tắc.
- **Duplicate transaction:** giao dịch bị tạo lặp do retry, import hoặc người dùng gửi lại; đây là vấn đề khác với duplicate master record.

Không dùng cùng một quy tắc để phát hiện trùng khách hàng, trùng vật tư và trùng hóa đơn. Định danh, hậu quả và điều kiện merge của từng domain khác nhau.

## 3. Xác định phạm vi và grain của matching

Trước khi chọn thuật toán, phải xác định:

1. Matching trong cùng một hệ thống, giữa hai hệ thống hay trên toàn tập đoàn?
2. Đối tượng là pháp nhân, địa điểm, cá nhân liên hệ, SKU, vật tư tồn kho hay tài khoản GL?
3. So khớp bản ghi đang active, cả lịch sử hay cả bản ghi blocked/inactive?
4. Có cần so khớp xuyên pháp nhân, xuyên quốc gia hoặc giữa các đơn vị kinh doanh không?
5. Một thực thể có thể có nhiều vai trò hoặc nhiều mã hợp lệ không?
6. Khi nào chỉ tạo cảnh báo, khi nào được liên kết, khi nào cần phê duyệt merge?

### 3.1. Grain theo từng domain

| Domain | Grain cần xác định | Ví dụ |
|---|---|---|
| Customer | Pháp nhân khách hàng, địa điểm, contact hay account group | Hai mã ERP có cùng pháp nhân; hai ship-to của cùng khách |
| Supplier | Pháp nhân cung cấp, site, remit-to, bank account hay contact | Cùng công ty có nhiều địa điểm giao và tài khoản thanh toán được phê duyệt |
| Material | Vật tư cơ sở, SKU/variant, packaging level hay service item | Một sản phẩm có size S/M/L hoặc một thùng gồm 12 hộp |
| GL account | Mã tài khoản trong chart/ledger/pháp nhân hay mapping group account | Cùng mã cục bộ ở hai chart khác nhau không mặc nhiên là cùng tài khoản |

### 3.2. Phạm vi matching phải được ghi thành rule

Ví dụ, rule “cùng mã số thuế thì cùng khách hàng” có thể hữu ích trong phạm vi pháp nhân doanh nghiệp nhưng vẫn cần ngoại lệ cho chi nhánh, đơn vị phụ thuộc, hồ sơ lịch sử hoặc dữ liệu sai. Rule “cùng barcode thì cùng vật tư” cũng cần kiểm tra chủ sở hữu GTIN, packaging level và trạng thái mã. Mọi rule cần nêu:

- Phạm vi áp dụng và loại bản ghi.
- Trường nào được dùng, nguồn nào có thẩm quyền.
- Điều kiện match và điều kiện loại trừ.
- Trường hợp phải review thủ công.
- Người phê duyệt, phiên bản và ngày hiệu lực.

## 4. Chuẩn hóa dữ liệu trước khi so khớp

Matching trên dữ liệu chưa chuẩn hóa thường tạo nhiều candidate sai hoặc bỏ sót bản ghi trùng. Tuy nhiên, chuẩn hóa quá mạnh cũng có thể làm hai thực thể khác nhau trở nên giống nhau. Cần lưu **giá trị gốc, giá trị chuẩn hóa và quy tắc đã áp dụng**.

### 4.1. Chuẩn hóa chung

- Loại bỏ khoảng trắng thừa ở đầu/cuối và chuẩn hóa khoảng trắng liên tiếp.
- Chuẩn hóa Unicode và cách biểu diễn dấu tiếng Việt để so sánh, nhưng giữ nguyên giá trị hiển thị gốc.
- Chuẩn hóa chữ hoa/thường khi thuộc tính không phân biệt hoa/thường.
- Chuẩn hóa dấu câu, ký tự phân cách và viết tắt theo từ điển được duyệt.
- Tách thành phần địa chỉ, số nhà, đường, phường/xã, quận/huyện, tỉnh/thành và quốc gia nếu có thể.
- Chuẩn hóa điện thoại theo mã quốc gia và định dạng thống nhất; không bỏ mã vùng một cách tùy tiện.
- Chuẩn hóa email theo quy tắc hợp lệ; không giả định mọi nhà cung cấp email đều xử lý dấu chấm hoặc phần cộng thêm giống nhau.
- Chuẩn hóa ngày, số tiền, tiền tệ và mã theo định dạng rõ ràng.

### 4.2. Không làm mất ý nghĩa khi chuẩn hóa

Một số thao tác có vẻ đơn giản nhưng có thể gây sai:

- Bỏ mọi hậu tố pháp lý như “TNHH”, “JSC”, “Ltd” có thể làm mất tín hiệu phân biệt giữa các pháp nhân. Nên lưu cả tên pháp lý và tên chuẩn hóa, xử lý hậu tố như một trường riêng.
- Bỏ toàn bộ số 0 đầu có thể làm thay đổi mã số thuế, mã khách hoặc mã vật tư.
- Xóa mọi dấu gạch trong mã vật tư có thể biến hai mã khác nhau thành một.
- Chuẩn hóa “1.000” thành 1000 mà không biết locale có thể hiểu nhầm dấu thập phân và dấu hàng nghìn.
- Chỉ dùng tên đường mà bỏ số nhà, tòa nhà hoặc mã bưu chính có thể làm hai địa chỉ khác nhau trở nên giống nhau.

### 4.3. Chuẩn hóa theo domain

| Domain | Trường | Chuẩn hóa/kiểm tra |
|---|---|---|
| Customer | Tên pháp lý | Unicode, dấu, viết tắt có từ điển, hậu tố pháp lý giữ riêng |
| Customer | Mã số thuế/đăng ký | Giữ số 0 đầu, chuẩn định dạng theo quốc gia, kiểm tra checksum nếu có |
| Customer | Địa chỉ | Tách thành phần, chuẩn địa danh theo danh mục, giữ địa chỉ gốc |
| Supplier | Tên và pháp nhân | Tên pháp lý, tên thương mại, quốc gia và loại hình pháp lý |
| Supplier | Bank account | Chuẩn định dạng theo quốc gia/ngân hàng, lưu bảo vệ; chỉ dùng theo chính sách và quyền |
| Material | SKU/GTIN/manufacturer part number | Giữ ký tự có ý nghĩa, kiểm tra độ dài/check digit khi áp dụng |
| Material | Mô tả/quy cách | Chuẩn đơn vị, kích thước, model, brand và packaging level |
| Material | UOM | Mapping về đơn vị chuẩn, kiểm tra hệ số quy đổi và chiều quy đổi |
| GL account | Account code | Chuẩn mã theo chart/ledger, không xóa số 0 hoặc dấu phân đoạn có ý nghĩa |
| GL account | Tên/loại/hierarchy | Chuẩn mô tả nhưng phải giữ semantics, account type, status và effective date |

## 5. Phương pháp phát hiện trùng

Không có một thuật toán duy nhất giải quyết mọi loại dữ liệu. Dự án thường kết hợp phương pháp xác định (deterministic) với phương pháp tương đồng (probabilistic/fuzzy).

### 5.1. Exact matching

So sánh giá trị bằng nhau sau khi chuẩn hóa theo rule. Ví dụ:

- Cùng Global Customer ID.
- Cùng mã số thuế đã xác minh trong cùng phạm vi pháp lý.
- Cùng GTIN hợp lệ và cùng packaging level.
- Cùng legacy ID trong cùng hệ thống nguồn.

Exact match có độ giải thích cao nhưng có thể bỏ sót near-duplicate do lỗi gõ, thiếu dữ liệu hoặc khác định dạng.

### 5.2. Deterministic composite matching

Kết hợp nhiều điều kiện theo logic đã xác định:

**Ví dụ khách hàng:** cùng mã số thuế + cùng quốc gia + cùng loại pháp nhân; hoặc cùng số đăng ký pháp lý và cùng tên pháp lý đã chuẩn hóa.

**Ví dụ nhà cung cấp:** cùng mã số thuế + cùng quốc gia + cùng loại hình pháp lý; trường hợp thiếu mã số thuế phải có tập thuộc tính khác và review chặt hơn.

**Ví dụ vật tư:** cùng GTIN + cùng packaging level; hoặc cùng manufacturer part number + brand + các thuộc tính kỹ thuật trọng yếu.

Composite rule dễ kiểm toán nhưng cần quản lý ngoại lệ. Nếu chỉ một trường sai hoặc thiếu, rule có thể không bắt được bản ghi trùng.

### 5.3. Fuzzy matching

Fuzzy matching đo mức tương đồng giữa các giá trị thay vì yêu cầu bằng nhau tuyệt đối. Một số kỹ thuật:

| Kỹ thuật | Ý tưởng | Phù hợp |
|---|---|---|
| Edit distance/Levenshtein | Số thao tác chèn, xóa, thay ký tự tối thiểu | Lỗi gõ ngắn ở tên/mã văn bản |
| Jaro/Jaro-Winkler | So sánh chuỗi, chú ý ký tự trùng và tiền tố | Tên người/tổ chức có sai khác nhỏ |
| Token similarity | So tập từ hoặc thứ tự từ | Tên công ty, địa chỉ, mô tả |
| N-gram/q-gram | So các đoạn ký tự liên tiếp | Tên, mã mô tả, chuỗi bị thiếu/ký tự sai |
| Phonetic matching | So cách phát âm gần nhau | Tên được viết theo cách nghe hoặc phiên âm |
| Numeric/date comparison | So giá trị số, khoảng thời gian hoặc sai lệch cho phép | Địa chỉ, số lượng, ngày và thuộc tính kỹ thuật |
| Embedding/semantic similarity | So ý nghĩa biểu diễn của văn bản | Mô tả sản phẩm hoặc nội dung dài; chỉ tạo candidate |

Điểm tương đồng văn bản không phải bằng chứng pháp lý. Ví dụ, hai tên “Minh An Trading” và “Minh Anh Trading” có thể gần nhau nhưng là hai pháp nhân khác nhau. Fuzzy score nên dùng để **xếp hạng candidate**, sau đó kiểm tra định danh và ngoại lệ.

### 5.4. Kết hợp nhiều trường

Một cặp bản ghi có thể được đánh giá bằng các tín hiệu:

- Trường định danh mạnh: mã số thuế, GTIN, mã đăng ký hoặc ID nguồn.
- Trường mô tả: tên pháp lý, tên thương mại, mô tả vật tư.
- Trường liên hệ/địa điểm: địa chỉ, điện thoại, email, quốc gia.
- Quan hệ nghiệp vụ: parent, bill-to, ship-to, manufacturer, preferred supplier.
- Trạng thái và thời gian: active, blocked, ngày hiệu lực, thời điểm tạo.

Trường có độ phân biệt thấp như tên phổ biến hoặc thành phố không nên có trọng số cao. Trường nhạy cảm như tài khoản ngân hàng có thể là tín hiệu rủi ro cần kiểm tra, nhưng không được tự dùng làm điều kiện merge.

## 6. Candidate generation: giảm số cặp cần so sánh

Nếu có N bản ghi và so từng cặp với nhau, số cặp cần xét là:

\[
\frac{N(N-1)}{2}.
\]

Với 100.000 bản ghi, số cặp lý thuyết gần 5 tỷ, khó xử lý trực tiếp. **Candidate generation/blocking** là bước thu hẹp phạm vi thành các cặp có khả năng trùng trước khi tính điểm chi tiết.

### 6.1. Blocking

Chia bản ghi vào các block dựa trên khóa hoặc thuộc tính:

- Cùng quốc gia + một phần mã số thuế.
- Cùng tiền tố tên chuẩn hóa + tỉnh/thành.
- Cùng GTIN hoặc manufacturer part number.
- Cùng brand + nhóm vật tư + dải kích thước.
- Cùng mã nguồn hoặc legacy reference.

Một bản ghi có thể thuộc nhiều block để giảm nguy cơ bỏ sót. Nếu chỉ block theo tên đầu tiên, bản ghi đảo thứ tự từ hoặc sai ký tự đầu có thể bị bỏ qua.

### 6.2. Sorted neighborhood

Sắp xếp theo một khóa chuẩn hóa, sau đó chỉ so các bản ghi nằm trong một cửa sổ lân cận. Cách này có thể tìm các chuỗi gần nhau mà không cần so mọi cặp, nhưng kết quả phụ thuộc khóa sắp xếp và kích thước cửa sổ.

### 6.3. Nhiều khóa blocking

Có thể tạo candidate từ nhiều chiến lược:

1. Block theo mã số thuế.
2. Block theo tên chuẩn hóa + địa chỉ.
3. Block theo điện thoại/email đã chuẩn hóa.
4. Block theo mã đăng ký hoặc định danh ngoài.
5. Block theo brand + manufacturer part number cho vật tư.

Sau đó hợp nhất danh sách candidate theo cặp ID duy nhất. Không coi việc hai bản ghi cùng block là bằng chứng duplicate; đó chỉ là lý do đưa chúng vào bước đánh giá.

### 6.4. Đo độ bao phủ candidate generation

Nếu candidate generation bỏ sót một cặp duplicate thật, bước scoring phía sau không thể phát hiện. Vì vậy cần đo:

\[
\text{Pair completeness}=
\frac{\text{Số cặp duplicate thật được tạo thành candidate}}
{\text{Tổng số cặp duplicate thật đã biết}}.
\]

Đồng thời đo reduction ratio: tỷ lệ số cặp đã loại khỏi không gian so sánh. Mục tiêu là giảm mạnh số cặp nhưng vẫn giữ được pair completeness đủ cao theo mức rủi ro.

## 7. Chấm điểm cặp bản ghi

### 7.1. Điểm tổng hợp minh họa

Một cách đơn giản là gán trọng số cho từng thuộc tính:

\[
S(A,B)=\sum_{i=1}^{k}w_i\,s_i(A,B)
\]

Trong đó:

- \(S(A,B)\) là điểm tương đồng của hai bản ghi A và B.
- \(w_i\) là trọng số của thuộc tính i; tổng trọng số có thể chuẩn hóa về 1 hoặc 100.
- \(s_i\) là mức tương đồng của thuộc tính, từ 0 đến 1 theo định nghĩa.

Điểm số là công cụ xếp hạng, không tự động là xác suất hai bản ghi cùng thực thể. Chỉ khi được hiệu chỉnh và kiểm chứng trên dữ liệu đại diện mới có thể diễn giải theo xác suất trong phạm vi mô hình.

### 7.2. Ví dụ trọng số cho customer

| Thuộc tính | Trọng số minh họa | Cách so sánh |
|---|---:|---|
| Mã số thuế/định danh pháp lý | 40 | Exact, conflict hoặc missing |
| Tên pháp lý chuẩn hóa | 20 | Token/Jaro-Winkler |
| Địa chỉ đăng ký | 15 | So thành phần địa chỉ |
| Điện thoại | 10 | Exact sau chuẩn hóa |
| Email/domain | 5 | Exact hoặc similarity |
| Quốc gia/loại pháp nhân | 10 | Exact/compatible/conflict |
| **Tổng** | **100** | |

Trọng số chỉ là điểm khởi đầu. Nếu mã số thuế là định danh mạnh và đã xác minh, có thể dùng làm rule quyết định hoặc hard signal. Nếu mã số thuế khác nhau và xác nhận hai pháp nhân khác nhau, điểm tên/địa chỉ cao không được phép tự động merge.

### 7.3. Không cộng điểm cho tín hiệu mâu thuẫn

Một số khác biệt phải được coi là **hard conflict**, không chỉ trừ vài điểm:

- Mã số thuế đã xác minh khác nhau và đại diện hai pháp nhân khác nhau.
- Hai GTIN thuộc hai packaging level khác nhau.
- Manufacturer part number khác nhau ở thuộc tính kỹ thuật trọng yếu.
- Hai GL account thuộc chart/ledger hoặc bản chất kế toán khác nhau.
- Ngày hiệu lực cho thấy một bản ghi đã được thay thế nhưng giao dịch lịch sử cần giữ riêng.

Hard conflict phải được ghi rõ trong rule và chuyển người có thẩm quyền nếu dữ liệu không đủ để kết luận.

## 8. Ngưỡng match, review và non-match

Không nên chỉ có hai trạng thái “trùng/không trùng”. Một vùng không chắc chắn giúp giảm cả merge nhầm và bỏ sót.

| Vùng | Điểm minh họa | Diễn giải | Hành động |
|---|---:|---|---|
| **Match candidate mạnh** | 90–100 | Nhiều tín hiệu nhất quán, không có hard conflict | Chuyển review/approval; chỉ auto-link nếu chính sách cho phép với khóa xác định mạnh |
| **Cần review** | 70–89 | Có dấu hiệu trùng nhưng còn thiếu hoặc mâu thuẫn nhẹ | Steward kiểm tra bằng chứng và quan hệ |
| **Non-match candidate** | Dưới 70 | Bằng chứng tương đồng yếu | Giữ riêng; vẫn cho phép tìm lại khi có dữ liệu mới |
| **Hard conflict** | Không phụ thuộc điểm | Có bằng chứng hai thực thể khác nhau hoặc rule cấm merge | Không merge; ghi lý do và có thể tạo quan hệ liên kết |

Các ngưỡng trên chỉ để minh họa. Phải hiệu chỉnh theo domain, phân bố dữ liệu, chi phí false positive/false negative và năng lực review. Một cặp có điểm 95 không tự động được merge nếu thiếu xác minh pháp lý hoặc có hard conflict.

### 8.1. False positive và false negative

- **False positive:** hệ thống kết luận hai bản ghi trùng nhưng thực tế là hai thực thể khác nhau. Hậu quả có thể là gộp nhầm công nợ, hợp đồng, lịch sử giao dịch, tồn kho hoặc quyền truy cập.
- **False negative:** hệ thống bỏ sót hai bản ghi thực chất trùng. Hậu quả có thể là tạo thêm mã, thanh toán lặp, báo cáo phân tán và dữ liệu không nhất quán.

Trong nhiều tình huống supplier và GL account, false positive có thể gây hậu quả rất lớn; vì vậy cần ngưỡng merge chặt, review độc lập và khả năng rollback. Với vật tư, false positive có thể làm gộp sai quy cách, UOM hoặc valuation, gây sai tồn kho và giá vốn.

### 8.2. Chi phí của lỗi khác nhau theo domain

| Domain | False positive có thể gây | False negative có thể gây |
|---|---|---|
| Customer | Gộp hai pháp nhân, sai thuế/công nợ/hạn mức | Trùng khách, lịch sử bán và hạn mức bị chia |
| Supplier | Trả tiền nhầm, gộp hồ sơ pháp lý khác nhau | Trùng NCC, báo cáo mua phân tán, khả năng thanh toán trùng |
| Material | Gộp SKU khác quy cách, sai tồn/giá vốn/lot | Tồn kho và mua hàng bị chia mã, không tận dụng được dữ liệu chung |
| GL account | Gộp sai bản chất hoặc báo cáo kế toán | COA phình lớn, mapping và báo cáo thiếu nhất quán |

## 9. Ví dụ định lượng: phát hiện customer near-duplicate

Giả sử hai hệ thống có hai bản ghi:

| Trường | Bản ghi A | Bản ghi B |
|---|---|---|
| Mã nội bộ | CRM-C100 | ERP-0045 |
| Tên pháp lý | Công ty TNHH Minh An | CTY TNHH MINH AN |
| Mã số thuế | 0312345678 | 0312345678 |
| Địa chỉ | 12 Nguyễn Huệ, Quận 1 | 12 Nguyen Hue, Q1 |
| Điện thoại | 0281234567 | +84 28 1234 567 |
| Quốc gia | VN | VN |

Giả sử điểm so khớp:

- Mã số thuế: exact match, 40/40.
- Tên pháp lý: similarity 0,92 × 20 = 18,4.
- Địa chỉ: similarity 0,85 × 15 = 12,75.
- Điện thoại: exact sau chuẩn hóa, 10/10.
- Email/domain: thiếu ở cả hai, không cộng điểm; ví dụ này giữ mẫu số cố định 100 theo quy tắc đã công bố.
- Quốc gia/loại pháp nhân: tương thích, 10/10.

Nếu giữ nguyên mẫu số 100 và không phân bổ lại trọng số thiếu, tổng điểm là:

\[
40+18{,}4+12{,}75+10+0+10=91{,}15.
\]

Điểm 91,15 tạo một candidate mạnh. Tuy nhiên, trước khi merge vẫn cần xác minh hồ sơ pháp lý, phạm vi pháp nhân, các địa chỉ/chi nhánh và giao dịch mở. Không nên tự động nâng điểm bằng cách chuẩn hóa hoặc suy đoán email còn thiếu.

Nếu hai mã số thuế khác nhau và đã được xác minh là hai pháp nhân độc lập, đây là hard conflict. Dù tên và địa chỉ gần như giống nhau, không được merge; có thể liên kết chúng dưới cùng một customer group nếu có bằng chứng quan hệ.

### 9.1. Lưu ý khi có trường bị thiếu

Có hai cách tính phổ biến:

1. **Giữ mẫu số cố định:** trường thiếu không đóng góp điểm; phù hợp khi muốn phạt việc thiếu thông tin nhưng có thể làm điểm thấp hơn.
2. **Chuẩn hóa theo trọng số trường có dữ liệu:** chia cho tổng trọng số các trường có thể so sánh; tránh phạt thiếu dữ liệu nhưng có thể tạo điểm cao giả khi chỉ còn một trường yếu.

Nếu dùng cách thứ hai, phải đặt điều kiện tối thiểu về số trường và loại trường mạnh. Không cho một cặp chỉ có tên phổ biến nhưng thiếu định danh pháp lý đạt ngưỡng tự động.

## 10. Quy tắc matching riêng cho khách hàng

### 10.1. Tín hiệu nên dùng

- Global ID, mã ERP/CRM và legacy ID đã được mapping.
- Mã số thuế, số đăng ký pháp lý, quốc gia và loại pháp nhân.
- Tên pháp lý và tên thương mại được lưu riêng.
- Địa chỉ đăng ký, địa chỉ bill-to và ship-to.
- Điện thoại, email/domain và website như tín hiệu bổ trợ.
- Quan hệ parent-child, payer, bill-to, ship-to và contact.

### 10.2. Các tình huống cần thận trọng

- Cùng thương hiệu nhưng khác pháp nhân.
- Cùng tập đoàn nhưng khác mã số thuế.
- Một pháp nhân có nhiều chi nhánh hoặc địa chỉ giao.
- Tên giao dịch giống nhau nhưng khác quốc gia.
- Khách cá nhân có tên phổ biến; không dùng tên làm khóa duy nhất.
- Dữ liệu cá nhân/định danh nhạy cảm chỉ được dùng khi có cơ sở và quyền xử lý phù hợp.

### 10.3. Kết quả xử lý

Nếu xác minh cùng pháp nhân, có thể giữ một Global Customer ID và nhiều local ID/alias. Nếu là công ty mẹ/con, giữ hai thực thể và liên kết hierarchy. Nếu là nhiều địa điểm giao hàng, giữ customer pháp lý và các ship-to riêng. Nếu chưa đủ bằng chứng, trạng thái là possible match chờ review, không merge.

## 11. Quy tắc matching riêng cho nhà cung cấp

### 11.1. Tín hiệu nên dùng

- Mã số thuế, số đăng ký, quốc gia và loại hình pháp lý.
- Tên pháp lý, tên thương mại và địa chỉ đăng ký.
- Mã nhà cung cấp ngoài, mã đăng ký trong portal.
- Quan hệ công ty mẹ/con, chi nhánh và remit-to.
- Tài khoản ngân hàng được bảo vệ như tín hiệu cảnh báo/rà soát, không phải căn cứ duy nhất để merge.

### 11.2. Tài khoản ngân hàng là tín hiệu rủi ro, không phải khóa merge

Hai supplier có thể dùng chung tài khoản nhận tiền do công ty mẹ thanh toán tập trung, đơn vị đại diện hoặc thỏa thuận hợp pháp; ngược lại, một supplier có thể có nhiều tài khoản theo tiền tệ/pháp nhân. Vì vậy:

- Không merge chỉ vì cùng số tài khoản.
- Không tự coi khác số tài khoản là hai nhà cung cấp khác nhau.
- Thay đổi tài khoản phải qua quy trình xác minh độc lập.
- Nếu một tài khoản xuất hiện ở nhiều supplier không có quan hệ rõ, tạo cảnh báo để Treasury/Compliance kiểm tra.
- Không hiển thị đầy đủ tài khoản trong báo cáo matching cho người không có quyền.

### 11.3. Nhà cung cấp trùng nhưng có lịch sử thanh toán

Trước khi merge, phải xác định invoice mở, payment pending, credit note, bank detail, withholding/tax status, hợp đồng và lịch sử giao dịch. Nếu hai bản ghi đang có payment run hoặc thay đổi ngân hàng chờ xử lý, cần dừng thao tác merge đến khi owner xác nhận trạng thái an toàn.

## 12. Quy tắc matching riêng cho vật tư

### 12.1. Tín hiệu nên dùng

- GTIN/barcode đã xác minh và packaging level.
- Manufacturer part number + brand/manufacturer.
- Model, kích thước, màu, vật liệu, công suất hoặc thông số kỹ thuật.
- Base UOM, purchase UOM, sales UOM và hệ số quy đổi.
- Item group, valuation class, lot/serial policy và trạng thái.
- Quan hệ product–SKU–packaging/kit.

### 12.2. Những trường hợp không được gộp chỉ theo mô tả

- Cùng tên nhưng khác kích thước hoặc công suất.
- Cùng sản phẩm nhưng khác màu/variant nếu kho và bán hàng quản lý riêng.
- Một mã là chiếc, một mã là thùng; chưa có quy tắc packaging hoặc conversion hợp lệ.
- Một vật tư quản lý lot/serial và một vật tư không quản lý.
- Hàng thay thế tương đương về công năng nhưng khác manufacturer part number.
- Service item và stock item có tên gần giống.

### 12.3. Quan hệ thay thế không phải duplicate

Hai vật tư có thể được phép thay thế nhau trong BOM hoặc đơn hàng nhưng vẫn là hai mã riêng. Nên dùng quan hệ substitute/alternative item, superseded-by hoặc product family thay vì merge. Khi một mã được thay thế, phải giữ lịch sử giao dịch và quy tắc sử dụng mã cũ.

## 13. Quy tắc matching riêng cho tài khoản GL

Tài khoản kế toán có ý nghĩa theo chart of accounts, ledger, pháp nhân, loại tài khoản, hierarchy và chính sách ghi sổ. Hai mã giống nhau ở hai chart khác nhau không nhất thiết là cùng một tài khoản; hai tên giống nhau cũng không chứng minh cùng bản chất.

### 13.1. Thuộc tính cần so sánh

- Chart of Accounts và phạm vi pháp nhân/ledger.
- Account code và tên chuẩn hóa.
- Account type/nature (asset, liability, equity, revenue, expense).
- Hierarchy, parent account và reporting line.
- Control/reconciliation account, open item management và currency rule.
- Dimension bắt buộc, posting restriction và trạng thái.
- Local-to-group mapping và ngày hiệu lực.

### 13.2. Cách xử lý

- Tài khoản cùng mã trong cùng chart/ledger và cùng định nghĩa có thể là bản sao cấu hình cần xác minh.
- Tài khoản local khác mã nhưng cùng bản chất có thể cần mapping về group account, không nhất thiết merge.
- Tài khoản có số dư hoặc giao dịch lịch sử không được xóa để hợp nhất đơn giản.
- Tài khoản khác bản chất, control behavior hoặc yêu cầu báo cáo phải giữ riêng.
- Finance Controller/Chief Accountant phê duyệt mọi quyết định hợp nhất, khóa hoặc mapping trọng yếu.

## 14. Từ candidate đến quyết định merge

Phát hiện trùng nên tạo **candidate pair** hoặc nhóm candidate kèm bằng chứng. Quyết định cuối phải qua workflow phù hợp với rủi ro.

### 14.1. Trạng thái đề xuất

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| New candidate | Cặp mới được thuật toán tạo ra | Chờ đánh giá |
| Strong candidate | Điểm cao, chưa thấy hard conflict | Ưu tiên review |
| Possible match | Có tín hiệu nhưng thiếu bằng chứng | Bổ sung dữ liệu hoặc xác minh |
| Confirmed duplicate | Người có thẩm quyền xác nhận cùng thực thể | Lập kế hoạch link/merge |
| Related, not duplicate | Có quan hệ nhưng là hai thực thể riêng | Tạo relationship |
| Rejected match | Đã xác nhận không trùng | Lưu lý do để tránh lặp cảnh báo |
| Deferred | Chưa đủ dữ liệu hoặc đang có giao dịch mở | Hẹn thời điểm xem lại |
| Merged | Đã hợp nhất theo phê duyệt | Giữ survivor ID, alias và audit |

### 14.2. Quy trình xử lý

1. Tạo candidate từ exact rules hoặc fuzzy scoring.
2. Hiển thị hai bản ghi, trường gốc, trường chuẩn hóa, nguồn và điểm từng thuộc tính.
3. Kiểm tra hard conflict và quan hệ nghiệp vụ.
4. Data steward đánh giá và đề xuất match, non-match hoặc related.
5. Domain owner/approver xác nhận theo mức rủi ro.
6. Xác định survivor record, Global ID và mapping local/legacy.
7. Kiểm tra giao dịch mở, quan hệ, tích hợp và quyền bị ảnh hưởng.
8. Thực hiện link/merge theo runbook, phát thông báo tới consumer.
9. Đối soát sau merge, theo dõi lỗi và lưu bằng chứng.

### 14.3. Khi nào chỉ link, không merge?

- Hai pháp nhân là công ty mẹ/con.
- Một khách hàng có nhiều địa điểm giao hoặc vai trò bill-to/payer.
- Một supplier có nhiều remit-to hoặc đơn vị thanh toán hợp lệ.
- Hai vật tư có quan hệ thay thế hoặc thuộc cùng product family.
- Hai tài khoản GL cần map về một group reporting line nhưng vẫn giữ local account.

Link giữ được quan hệ mà không làm mất tính độc lập của các bản ghi.

## 15. Survivorship: chọn bản ghi chuẩn và giữ thuộc tính đúng

Sau khi xác nhận duplicate, không phải lúc nào cũng chọn bản ghi mới nhất hoặc bản ghi có nhiều trường nhất. Cần chọn **survivor** cho định danh và xác định nguồn chuẩn cho từng thuộc tính.

### 15.1. Quy tắc survivorship theo thuộc tính

| Thuộc tính | Quy tắc ưu tiên gợi ý |
|---|---|
| Global ID | ID đã được MDM cấp hoặc ID được chọn theo chính sách tập đoàn |
| Tên pháp lý | Nguồn pháp lý đã xác minh, không đơn giản chọn tên dài hơn |
| Tax ID/registration | Giá trị đã xác minh từ nguồn có thẩm quyền |
| Contact | CRM hoặc nguồn liên hệ hiện hành có consent/quyền sử dụng phù hợp |
| Credit terms/limit | ERP Finance theo phê duyệt có hiệu lực |
| Supplier bank account | Treasury-controlled verified record; không lấy giá trị mới nhất nếu chưa xác minh |
| Material description | PIM/Product owner theo ngôn ngữ và mục đích |
| Base UOM/conversion | ERP/Inventory/Supply Chain đã xác minh và kiểm thử |
| Valuation class | Finance/Costing theo chính sách kế toán |
| GL account type/hierarchy | Finance Controller/COA governance |

### 15.2. Giữ lịch sử và alias

Sau merge cần giữ:

- Survivor ID và các ID cũ.
- Nguồn gốc từng thuộc tính và ngày hiệu lực.
- Bản ghi nào bị merge, khi nào, bởi ai và theo quyết định nào.
- Giao dịch/quan hệ được chuyển tham chiếu hay chỉ tạo alias.
- Các hệ thống consumer đã nhận thay đổi và version nào.
- Khả năng unmerge/rollback theo chính sách.

Không ghi đè dữ liệu gốc mà không lưu lineage. Nếu sau này phát hiện merge sai, doanh nghiệp cần biết bản ghi trước merge và quan hệ ban đầu để khôi phục.

## 16. Quản lý cluster và tránh merge dây chuyền sai

Khi có nhiều hơn hai bản ghi, hệ thống có thể tạo đồ thị candidate. Nếu A giống B và B giống C, không có nghĩa A chắc chắn cùng thực thể với C. Đây là vấn đề **transitivity** trong entity resolution.

Ví dụ:

- A: Công ty Minh An, tax ID X, địa chỉ 12 Nguyễn Huệ.
- B: MINH AN CO., tax ID X, địa chỉ 12 Nguyen Hue.
- C: Minh An Logistics, tax ID Y, cùng địa chỉ tòa nhà.

A có thể là duplicate của B; B và C có tên/địa chỉ tương tự nhưng tax ID khác và có thể là hai pháp nhân. Nếu hệ thống chỉ nối các cạnh tương đồng rồi lấy toàn bộ connected component làm một cluster, có thể gộp nhầm C vào A.

### 16.1. Quy tắc cluster

- Xác định hard conflict giữa mọi thành viên hoặc theo representative có thẩm quyền.
- Kiểm tra tính nhất quán của định danh mạnh, không chỉ điểm pairwise.
- Không tự động merge cả connected component nếu các cặp chưa được xác minh.
- Dùng cluster review cho nhóm nhiều bản ghi, có thể chia thành nhiều thực thể chuẩn.
- Lưu lý do từng cạnh match và quyết định của từng cặp.
- Đặt giới hạn kích thước hoặc yêu cầu review cấp cao khi cluster tăng bất thường.

### 16.2. Merge nhiều bản ghi

Trước khi merge cluster, phải xác định:

1. Có bao nhiêu thực thể pháp lý/vật tư/tài khoản thực sự?
2. Bản ghi nào là duplicate của cùng một thực thể?
3. Bản ghi nào chỉ là quan hệ parent-child, variant, site hoặc alias?
4. Có giao dịch mở hoặc phụ thuộc nào ngăn merge?
5. Survivor ID và thuộc tính chuẩn của từng thực thể là gì?

## 17. Ngăn tạo duplicate mới

Data cleansing một lần sẽ không bền nếu quy trình tạo mới vẫn cho phép nhập bản sao. Cần kết hợp phòng ngừa tại điểm nhập với kiểm tra định kỳ.

### 17.1. Kiểm tra trước khi tạo

- Tìm kiếm exact theo ID, tax ID, GTIN hoặc mã ngoài.
- Tìm kiếm fuzzy theo tên, địa chỉ và thuộc tính liên quan.
- Hiển thị candidate gần giống trước khi cấp mã mới.
- Cho phép requester chọn bản ghi hiện có hoặc giải thích vì sao cần bản ghi mới.
- Bắt buộc bằng chứng/approval khi bỏ qua cảnh báo duplicate.

### 17.2. Kiểm soát theo domain

**Customer:** tìm theo tax ID, tên pháp lý, địa chỉ và parent; phân biệt pháp nhân với ship-to/contact.

**Supplier:** tìm theo tax ID, registration, tên, địa chỉ; cảnh báo tài khoản ngân hàng xuất hiện ở nhiều hồ sơ; thay đổi bank detail theo workflow độc lập.

**Material:** tìm theo GTIN, manufacturer part number, brand, UOM và thuộc tính kỹ thuật; kiểm tra packaging/variant.

**GL account:** tìm tài khoản tương tự trong cùng chart/ledger, hierarchy và account type; yêu cầu Finance xác nhận trước khi tạo mới.

### 17.3. Quy trình ngoại lệ

Nếu người dùng xác nhận cần tạo bản ghi mới dù có candidate:

- Ghi lý do không phải duplicate.
- Đính kèm bằng chứng phân biệt (legal ID, quy cách, UOM, chart/ledger).
- Yêu cầu owner phê duyệt theo mức rủi ro.
- Lưu candidate đã từ chối và lý do để tránh cảnh báo lặp không cần thiết.
- Đánh giá lại nếu dữ liệu hoặc phạm vi thay đổi.

## 18. Đánh giá chất lượng thuật toán và KPI

Không chỉ đo số duplicate tìm thấy. Cần biết hệ thống có bỏ sót không, có tạo quá nhiều candidate sai không và quyết định merge có gây hậu quả không.

### 18.1. Metric chính

| Metric | Công thức/ý nghĩa |
|---|---|
| **Pair precision** | Cặp được dự đoán là duplicate và thực sự duplicate / tổng cặp được dự đoán duplicate |
| **Pair recall** | Cặp duplicate thật được phát hiện / tổng cặp duplicate thật trong tập kiểm thử |
| **F1** | Trung bình điều hòa của precision và recall |
| **Pair completeness** | Cặp duplicate thật được tạo candidate / tổng cặp duplicate thật đã biết |
| **Reduction ratio** | Tỷ lệ cặp so sánh được loại bỏ nhờ blocking |
| **False merge rate** | Số quyết định merge sai / tổng quyết định merge |
| **Merge reversal rate** | Số merge phải đảo do xác định sai / tổng merge |
| **Unresolved candidate backlog** | Số candidate đang chờ review theo tuổi và mức rủi ro |
| **New duplicate creation rate** | Số duplicate mới phát sinh trong kỳ / tổng bản ghi mới hoặc cập nhật |
| **Downstream impact** | Số giao dịch, invoice, PO, inventory record hoặc journal bị ảnh hưởng bởi duplicate |

Precision/recall ở mức cặp khác với độ đúng ở mức thực thể/cluster. Một hệ thống có thể tìm đúng nhiều cặp nhưng vẫn tạo cluster sai nếu merge dây chuyền. Cần kiểm tra cả pair-level và entity-level.

### 18.2. Ví dụ tính precision và recall

Giả sử một tập test có nhãn đúng gồm 100 cặp duplicate và 900 cặp non-duplicate. Hệ thống dự đoán 120 cặp là duplicate; trong đó 90 cặp đúng, 30 cặp sai. Hệ thống bỏ sót 10 cặp duplicate thật.

\[
\text{Precision}=\frac{90}{90+30}=75\%.
\]

\[
\text{Recall}=\frac{90}{90+10}=90\%.
\]

\[
F1=2\times\frac{0{,}75\times0{,}90}{0{,}75+0{,}90}
\approx81{,}82\%.
\]

Mô hình phát hiện được phần lớn duplicate nhưng 1/4 candidate dự đoán là trùng lại sai. Nếu các candidate đó được tự động merge, rủi ro false positive có thể không chấp nhận được. Cần tăng precision ở ngưỡng merge hoặc chuyển vùng điểm trung gian sang review.

### 18.3. Theo dõi theo domain và phân khúc

Không gộp metric customer, supplier, material và GL account thành một tỷ lệ chung. Cần tách theo:

- Pháp nhân, quốc gia và nguồn hệ thống.
- Nhà cung cấp lớn/nhỏ, khách hàng doanh nghiệp/cá nhân.
- Loại vật tư, packaging, UOM và nhóm kỹ thuật.
- Chart/ledger và account type.
- Exact match, fuzzy match và rule version.
- Nhóm bản ghi mới, legacy, active, blocked và inactive.

## 19. Migration và mapping sau khi phát hiện trùng

Phát hiện trùng chỉ là bước đầu. Kết quả phải được chuyển thành mapping và kế hoạch nạp dữ liệu có thể kiểm chứng.

### 19.1. Các bảng mapping cần có

| Trường | Ý nghĩa |
|---|---|
| Source system | Hệ thống nguồn |
| Source record ID | ID bản ghi gốc |
| Target/global ID | ID chuẩn hoặc ID ERP mới |
| Match group/cluster ID | Nhóm candidate/duplicate đã xác minh |
| Match decision | Match, non-match, related, deferred |
| Decision evidence | Các trường và bằng chứng hỗ trợ |
| Survivor ID | Bản ghi được giữ làm chuẩn nếu đã merge |
| Effective date | Ngày mapping có hiệu lực |
| Status | Proposed, approved, loaded, reconciled, rejected |
| Approver/audit | Người quyết định, ngày và tham chiếu phê duyệt |

### 19.2. Thứ tự xử lý migration

1. Profile dữ liệu nguồn và xác định duplicate candidate.
2. Chuẩn hóa giá trị và tạo khóa blocking.
3. Chạy matching, review và adjudicate.
4. Chốt survivor, Global ID, alias và cross-reference.
5. Kiểm tra quan hệ và giao dịch mở.
6. Nạp master đã được duyệt vào ERP đích.
7. Cập nhật tham chiếu hệ thống tích hợp theo mapping.
8. Đối soát số bản ghi, quan hệ, giao dịch, số dư và ngoại lệ.
9. Chạy delta cuối và kiểm tra không tạo lại duplicate.
10. Data owner ký xác nhận theo domain.

### 19.3. Không tự sửa lịch sử giao dịch khi merge master

Một khách hàng duplicate có thể đã có invoice, receipt và credit note ở cả hai mã. Trước khi chuyển tham chiếu, phải xác định:

- Các chứng từ đã ghi sổ có được phép thay đổi master reference không?
- Có cần giữ mã khách cũ để tra cứu và báo cáo?
- Số dư AR của hai mã có thể gộp không, có khác pháp nhân/tiền tệ/điều khoản không?
- Payment hoặc dispute đang mở có bị ảnh hưởng không?
- Hệ thống downstream nào đang dùng ID cũ?

Với vật tư, cần kiểm tra tồn theo kho, lot/serial, valuation layer, open PO, open SO, BOM và lịch sử thay thế. Với GL account, cần giữ journal history và mapping báo cáo. Merge master không phải lý do để viết lại chứng từ đã khóa hoặc đã báo cáo.

## 20. Quy trình triển khai phát hiện trùng trong dự án ERP

### Bước 1. Chốt mục tiêu và phạm vi

Chọn domain, loại thực thể, hệ thống nguồn, pháp nhân và mục tiêu: giảm trùng, tạo Global ID, chuẩn bị migration hay ngăn tạo mới.

### Bước 2. Xác định định danh và quy tắc phân biệt

Chọn natural key, surrogate key, thuộc tính mạnh/yếu, quan hệ hợp lệ và hard conflict. Chủ domain phải xác nhận trường hợp nào được coi là cùng thực thể.

### Bước 3. Profiling và chuẩn hóa

Đo missing, invalid, duplicate sơ bộ, định dạng, chất lượng và mức độ bao phủ từng trường. Giữ raw value và normalized value.

### Bước 4. Tạo candidate

Thiết kế blocking theo nhiều khóa, kiểm tra pair completeness và reduction ratio. Không dùng candidate generation như quyết định merge.

### Bước 5. Scoring và threshold

Hiệu chỉnh trọng số, ngưỡng, hard conflict và vùng review trên bộ dữ liệu có nhãn. Tách test holdout khỏi dữ liệu dùng điều chỉnh rule.

### Bước 6. Review và adjudication

Steward xem bằng chứng, domain owner xử lý trường hợp rủi ro, ghi quyết định match/non-match/related/deferred.

### Bước 7. Survivorship và mapping

Chọn Global ID/survivor, quy tắc theo thuộc tính, alias, ngày hiệu lực và cross-reference.

### Bước 8. Merge/link và kiểm thử

Chỉ thực hiện sau phê duyệt, kiểm tra giao dịch mở, quyền, quan hệ và consumer. Test rollback/unmerge nếu quy trình hỗ trợ.

### Bước 9. Migration, cutover và giám sát

Nạp dữ liệu đã duyệt, đối soát, chạy delta và bật duplicate prevention tại điểm tạo mới. Theo dõi KPI và backlog sau go-live.

## 21. Bộ kiểm thử SIT/UAT và tiêu chí nghiệm thu

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **DUP-01** | Customer trùng exact theo Global ID | Nhận diện cùng thực thể, không tạo mã active mới |
| **DUP-02** | Customer sai dấu/viết tắt nhưng cùng tax ID đã xác minh | Tạo candidate mạnh và hiển thị bằng chứng |
| **DUP-03** | Công ty mẹ/con cùng tên nhưng tax ID khác | Giữ riêng, tạo quan hệ parent-child nếu có căn cứ |
| **DUP-04** | Customer có nhiều ship-to | Không merge ship-to thành pháp nhân |
| **DUP-05** | Một pháp nhân có vai trò customer và supplier | Liên kết role theo Party ID nếu mô hình hỗ trợ; giữ thuộc tính từng vai trò |
| **DUP-06** | Supplier tên gần giống nhưng tax ID khác | Không auto-merge; chuyển xác minh |
| **DUP-07** | Supplier có cùng bank account | Tạo cảnh báo theo chính sách, không tự merge |
| **DUP-08** | Supplier thay đổi bank account | Kích hoạt quy trình xác minh độc lập và approval |
| **DUP-09** | Material cùng GTIN nhưng khác packaging level | Không merge nếu là cấp đóng gói khác nhau |
| **DUP-10** | Material cùng tên nhưng khác kích thước/UOM | Giữ riêng hoặc tạo quan hệ variant/packaging |
| **DUP-11** | Manufacturer part number trùng nhưng brand khác | Kiểm tra chủ sở hữu/namespace; không kết luận chỉ từ mã |
| **DUP-12** | GL account cùng tên nhưng khác chart/ledger | Giữ phạm vi riêng hoặc mapping theo Finance |
| **DUP-13** | Candidate score nằm vùng review | Đưa đúng queue, không tự merge |
| **DUP-14** | Pair có hard conflict dù score cao | Chặn merge và lưu lý do |
| **DUP-15** | Cluster A–B, B–C nhưng A–C hard conflict | Không merge cả cluster theo tính bắc cầu |
| **DUP-16** | Merge có giao dịch mở và alias | Giữ mapping, lịch sử và tham chiếu theo kế hoạch |
| **DUP-17** | Merge nhầm cần unmerge | Khôi phục mapping/quan hệ theo quyền, có audit |
| **DUP-18** | Import/retry cùng source ID | Không tạo thêm master duplicate |
| **DUP-19** | Bản ghi inactive trùng với active | Giữ lịch sử, xử lý theo trạng thái và chính sách |
| **DUP-20** | Mapping source-to-target thiếu hoặc xung đột | Chặn load hoặc đưa exception, không tự chọn ID |

### 21.1. Tiêu chí nghiệm thu

- Định nghĩa duplicate và grain được Data Owner từng domain phê duyệt.
- Bộ dữ liệu kiểm thử có nhãn đúng, bao gồm match, non-match, related và hard conflict.
- Chuẩn hóa giữ giá trị gốc và không làm mất số 0 đầu, UOM, pháp nhân hoặc ý nghĩa mã.
- Candidate generation có pair completeness đo được và reduction ratio phù hợp.
- Precision/recall và false merge rate đạt mục tiêu đã phê duyệt theo domain.
- Vùng review có queue, owner, SLA, bằng chứng và quyết định được lưu.
- Hard conflict chặn merge bất kể điểm fuzzy.
- Survivorship theo thuộc tính có nguồn, ngày hiệu lực và approver.
- Merge giữ Global ID, alias, legacy mapping, quan hệ và lịch sử giao dịch.
- Consumer nhận mapping/version; retry không tạo duplicate mới.
- Có quy trình unmerge/rollback hoặc xử lý sai merge được kiểm thử.
- Duplicate prevention được bật tại điểm tạo mới và có KPI theo dõi sau go-live.

## 22. Bài tập vận dụng

### Đề bài

Một doanh nghiệp đang chuẩn bị migration dữ liệu sang ERP mới. Bộ mẫu có bốn cặp candidate:

| Cặp | Bản ghi A | Bản ghi B | Dữ kiện bổ sung |
|---|---|---|---|
| **A** | Công ty TNHH Minh An, tax ID 0312345678, địa chỉ 12 Nguyễn Huệ | CTY TNHH MINH AN, cùng tax ID, địa chỉ 12 Nguyen Hue | Cùng pháp nhân theo hồ sơ xác minh |
| **B** | Minh An Trading, tax ID 0311111111 | Minh An Logistics, tax ID 0312222222 | Cùng thương hiệu tập đoàn, khác pháp nhân |
| **C** | Vật tư MAT-01, GTIN 0891234567890, hộp 10 chiếc | Vật tư MAT-02, cùng mô tả và GTIN, thùng 12 hộp | Packaging level khác nhau, quan hệ quy đổi cần xác minh |
| **D** | Supplier SUP-01, tax ID 0313333333, bank account kết thúc 1234 | Supplier SUP-99, tax ID 0314444444, cùng bank account kết thúc 1234 | Chưa rõ có quan hệ công ty mẹ hoặc ủy quyền thanh toán |

Với cặp A, dùng trọng số minh họa: tax ID 40; tên 20; địa chỉ 15; điện thoại 10; email 5; quốc gia/loại pháp nhân 10. Điểm similarity: tax ID 1,00; tên 0,92; địa chỉ 0,85; điện thoại 1,00; email không có ở cả hai; quốc gia/loại pháp nhân 1,00. Dùng mẫu số cố định 100, trường thiếu không cộng điểm.

**Yêu cầu:**

1. Tính điểm cặp A và giải thích vì sao vẫn cần xác minh trước merge.
2. Phân loại cặp B, C và D: duplicate, related hay cần review? Nêu bằng chứng.
3. Đề xuất candidate rule và hard conflict cho từng domain.
4. Nêu cách xử lý survivor/alias cho cặp A nếu được xác nhận trùng.
5. Đề xuất ít nhất năm test case để tránh merge nhầm trong migration.

### Gợi ý tự đối chiếu

Điểm cặp A:

\[
40(1{,}00)+20(0{,}92)+15(0{,}85)+10(1{,}00)+5(0)+10(1{,}00)
=91{,}15.
\]

Cặp A là candidate mạnh và có bằng chứng cùng pháp nhân; sau khi domain owner xác nhận, có thể chọn Global ID/survivor, giữ mã CRM/ERP cũ như alias và mapping, kiểm tra giao dịch mở trước khi merge.

Cặp B là hai pháp nhân khác tax ID đã xác định, nên giữ riêng và có thể liên kết cùng parent/customer group. Cặp C không được merge chỉ vì GTIN/mô tả giống; packaging level khác, cần xác minh GTIN có được dùng ở nhiều cấp đóng gói hay không và thiết kế quan hệ pack/UOM. Cặp D là cảnh báo rủi ro cần Treasury/Compliance xác minh độc lập; cùng tài khoản ngân hàng không chứng minh cùng supplier và không cho phép merge tự động.

Test nên bao gồm: tax ID khác nhưng tên giống; cùng tax ID nhưng khác địa chỉ giao; vật tư cùng mô tả nhưng khác UOM/packaging; supplier cùng bank account nhưng khác pháp nhân; candidate có hard conflict dù score cao; merge giữ alias và giao dịch lịch sử; retry không tạo mã mới.

## 23. Checklist trước khi nghiệm thu phát hiện trùng

- [ ] Đã xác định grain và định nghĩa duplicate riêng cho customer, supplier, material và GL account.
- [ ] Đã phân biệt duplicate với parent-child, ship-to, remit-to, variant, substitute và group mapping.
- [ ] Có khóa mạnh, khóa bổ trợ và hard conflict theo từng domain.
- [ ] Giá trị gốc được giữ; chuẩn hóa có version và không làm mất ý nghĩa mã/UOM/pháp nhân.
- [ ] Candidate generation dùng nhiều blocking key và có đo pair completeness.
- [ ] Exact, deterministic và fuzzy matching có mục đích và phạm vi rõ.
- [ ] Trọng số/threshold được kiểm chứng trên dữ liệu có nhãn và tách test holdout.
- [ ] Có ba vùng match/review/non-match hoặc cơ chế tương đương.
- [ ] False positive/negative được đánh giá theo hậu quả nghiệp vụ.
- [ ] Bank account không được dùng làm khóa merge supplier; cảnh báo được xử lý theo quyền.
- [ ] Material được kiểm tra GTIN, packaging, UOM, quy cách, lot/serial và valuation.
- [ ] GL account được so trong đúng chart/ledger, account type và hierarchy.
- [ ] Cluster không được merge theo tính bắc cầu khi chưa kiểm tra hard conflict.
- [ ] Review có Data Steward, Data Owner, approver, SLA và bằng chứng.
- [ ] Survivorship theo thuộc tính có nguồn chuẩn, effective date và audit.
- [ ] Merge/link giữ Global ID, alias, legacy ID, quan hệ và lịch sử.
- [ ] Có unmerge/rollback hoặc quy trình khắc phục merge sai.
- [ ] Mapping source-to-target được load thử và đối soát.
- [ ] Duplicate prevention hoạt động tại điểm tạo mới và theo dõi sau go-live.
- [ ] KPI có precision, recall, false merge, backlog, duplicate creation và downstream impact.

## Kết luận

Phát hiện trùng khách hàng, nhà cung cấp và vật tư là bài toán nhận diện thực thể, không chỉ là so sánh chuỗi. Dự án cần xác định đúng grain, chuẩn hóa có kiểm soát, dùng định danh mạnh và fuzzy matching để tạo candidate, rồi đánh giá theo ngưỡng và hard conflict riêng từng domain. Quyết định merge phải có Data Owner, bằng chứng, survivor, alias, mapping và kiểm tra giao dịch liên quan. Khi phòng ngừa duplicate tại điểm tạo mới, đo chất lượng bằng precision/recall và giữ audit trail xuyên suốt migration, ERP có thể duy trì dữ liệu chủ nhất quán mà vẫn bảo toàn quan hệ và lịch sử nghiệp vụ.
