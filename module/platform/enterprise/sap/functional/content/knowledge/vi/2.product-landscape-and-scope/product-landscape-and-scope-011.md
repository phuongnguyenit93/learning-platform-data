# Tìm đối tác và vật tư trên Fiori hoặc SAP GUI rồi lọc kết quả và lưu biến thể tìm kiếm

## Mục tiêu học tập

Tìm đúng đối tác hoặc vật tư là bước nhỏ nhưng quyết định chất lượng của cả quy trình SAP. Chọn nhầm hai nhà cung cấp có tên gần giống có thể làm sai công nợ; chọn vật tư đúng mô tả nhưng khác đơn vị hoặc chưa có dữ liệu tại plant cần dùng có thể làm quy trình mua, bán hoặc sản xuất không chạy được.

Bài học hướng dẫn cách tìm, thu hẹp và xác minh kết quả trên SAP Fiori hoặc SAP GUI, sau đó lưu cách tìm để tái sử dụng khi ứng dụng hỗ trợ. Mục tiêu là kiểm tra dữ liệu chủ phục vụ nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; không tạo hoặc sửa đối tác, vật tư trong quá trình tra cứu.

Sau bài học, bạn có thể:

- Chọn đúng nơi tìm theo nền tảng, đối tượng và mục đích.
- Kết hợp mã, mô tả, thuộc tính và phạm vi tổ chức để lọc kết quả.
- Phân biệt tìm ứng dụng, tìm đối tượng, value help/F4 và bộ lọc danh sách.
- Phân biệt view Fiori, selection variant và ALV layout trên SAP GUI.
- Lưu, gọi lại và kiểm chứng thiết lập tìm kiếm mà không nhầm với việc lưu dữ liệu chủ.

Tên nút, ứng dụng, trường lọc và khả năng lưu phụ thuộc sản phẩm, release, cấu hình và quyền. Các hướng dẫn sau nêu luồng thao tác và cách kiểm tra; không giả định mọi màn hình đều có cùng chức năng.

## 1. Chuẩn bị thông tin trước khi tìm

### 1.1. Xác định hệ thống và đối tượng

Trước khi nhập từ khóa, cần biết:

| Câu hỏi | Ví dụ |
|---|---|
| Đang ở hệ thống nào? | Môi trường kiểm thử của ERP phục vụ company code được giao |
| Đối tượng nào cần tìm? | Business Partner, supplier, customer hoặc material/product |
| Cần dùng cho nghiệp vụ gì? | Nhà cung cấp để mua hàng; vật tư để sản xuất tại plant HN01 |
| Biết thông tin nào đáng tin? | Mã nội bộ, tên pháp nhân, thành phố, nhóm vật tư, quy cách |
| Cần xác minh phạm vi nào? | Company code, purchasing organization, plant hoặc sales area |
| Cần xem trạng thái nào? | Có bị chặn hoặc có dữ liệu liên quan trong phạm vi cần dùng không |

Tìm đúng tên ở cấp dữ liệu chung chưa chứng minh đối tượng dùng được cho bước nghiệp vụ cụ thể. Một nhà cung cấp có thể có dữ liệu mua nhưng chưa có dữ liệu kế toán cần thiết trong company code đang xét. Vật tư có thể tồn tại nhưng thiếu dữ liệu tại plant hoặc phạm vi bán cần dùng.

### 1.2. Chọn đường truy cập phù hợp

| Nhu cầu | Đường tìm thường gặp |
|---|---|
| Biết đối tượng nhưng chưa biết ứng dụng | Tìm ứng dụng theo tên/năng lực hoặc dùng menu đã được cung cấp |
| Tìm nhanh một đối tượng từ launchpad | Enterprise search nếu được triển khai cho đối tượng và người dùng |
| Tìm, lọc và so sánh nhiều đối tác | Ứng dụng danh sách BP/supplier/customer phù hợp |
| Tìm và xem nhiều vật tư | Ứng dụng product/material master hoặc danh sách vật tư |
| Chọn mã cho một trường trên giao dịch | Value help trên Fiori hoặc F4/search help trên GUI |
| Xem chi tiết vật tư đã biết mã trên GUI | Display Material, thường là MM03 trong các hệ thống hỗ trợ |

Trong S/4HANA, các ứng dụng như Manage Business Partner Master Data hoặc Manage Supplier Master Data có thể hỗ trợ tìm và hiển thị đối tác; khả năng cụ thể cần đối chiếu với hệ thống. [SAP Learning — Creating Business Partners](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-business-partners).

Trên ECC, dữ liệu customer/vendor và đường tra cứu có thể khác. Không mặc định phải dùng cùng ứng dụng BP như S/4HANA. Đồng thời, Fiori là kênh truy cập; một ứng dụng mở từ launchpad có thể sử dụng công nghệ giao diện khác và không có cơ chế lưu view giống danh sách Fiori khác.

## 2. Hiểu các lớp tìm kiếm và lọc

### 2.1. Tìm ứng dụng khác tìm dữ liệu

Tìm “supplier” trong danh mục ứng dụng có thể trả về tên ứng dụng. Tìm supplier trong phạm vi đối tượng của enterprise search có thể trả về các đối tác. Hai thao tác không tạo cùng loại kết quả.

Nếu kết quả là các ô ứng dụng, hãy mở ứng dụng phù hợp rồi tìm đối tượng trong đó. Nếu kết quả là danh sách đối tác, kiểm tra phạm vi tìm trước khi chọn. Không kết luận không có đối tác chỉ vì đang tìm trong phần ứng dụng.

### 2.2. Tìm toàn cục khác tìm trong một ứng dụng

Enterprise search có thể tìm đối tượng trên những phạm vi được cấu hình; ứng dụng chuyên biệt có thể cung cấp trường lọc và góc nhìn khác. Search scope, quyền và khả năng được triển khai quyết định dữ liệu hiển thị.

SAP mô tả tìm kiếm toàn cục trong launchpad với khả năng chọn phạm vi đối tượng và truy cập chi tiết, đồng thời các ứng dụng dữ liệu chủ có tiêu chí tìm riêng. [SAP Learning — Understanding the Structure Behind the SAP Fiori Launchpad](https://learning.sap.com/courses/functions-innovations-in-sap-s-4hana-sales/understanding-the-structure-behind-the-sap-fiori-launchpad_b663165b-51dc-4193-a585-05ecc89a5c56).

### 2.3. Value help/F4 giúp chọn giá trị cho một trường

Value help có thể mở cửa sổ tìm mã, tab tìm kiếm hoặc danh sách có điều kiện. Kết quả có thể đã bị giới hạn theo ngữ cảnh của trường: đối tượng được phép dùng ở bước hiện tại, plant đang chọn hoặc các điều kiện của ứng dụng.

Vì vậy, một mã không xuất hiện trong value help không đủ chứng minh nó hoàn toàn không tồn tại. Có thể cần tra trong ứng dụng dữ liệu chủ phù hợp để hiểu trạng thái hoặc phạm vi.

### 2.4. Bộ lọc chọn dữ liệu và bộ lọc bảng có thể khác nhau

Một filter bar có thể xác định tập dữ liệu ứng dụng truy xuất. Bộ lọc ở cột bảng tiếp tục giới hạn những dòng đang hiển thị theo cơ chế của bảng. Trong một số ứng dụng, việc tìm chỉ áp dụng cho phần dữ liệu đã được tải hoặc có giới hạn kết quả.

Cần quan sát thông báo số kết quả, giới hạn dòng và chức năng tải tiếp. Không dùng việc đã lọc vài dòng trên trang đầu để khẳng định đã kiểm tra toàn bộ dữ liệu.

### 2.5. Cách nhập điều kiện cần được xác minh theo trường

- Nếu biết mã, ưu tiên điều kiện bằng đúng mã hoặc chọn mã từ value help.
- Với tên/mô tả, dùng toán tử như “contains” hoặc “starts with” nếu giao diện cung cấp.
- Ký tự `*` được nhiều search help GUI hỗ trợ như ký tự đại diện, nhưng không áp dụng máy móc cho mọi ô tìm kiếm Fiori hoặc mọi trường.
- Không mặc định `%`, dấu phẩy, khoảng trắng hoặc dấu nháy có cùng nghĩa ở mọi nơi.
- Với nhiều giá trị, khoảng hoặc điều kiện loại trừ, kiểm tra biểu diễn điều kiện sau khi xác nhận.

Các điều kiện ở nhiều trường thường cùng thu hẹp tập tìm, nhưng logic kết hợp cụ thể phải được đọc trên giao diện hoặc tài liệu của ứng dụng. Nếu chọn nhiều giá trị cùng trường, cần biết chúng được hiểu là các lựa chọn thay thế hay một quy tắc khác.

## 3. Tìm và lọc đối tác trên SAP Fiori

### Bước 1 — Mở đúng ứng dụng hoặc phạm vi tìm

Từ launchpad, mở ứng dụng tra cứu BP/supplier/customer được tổ chức cung cấp. Nếu dùng enterprise search, chọn loại đối tượng phù hợp khi có chức năng chọn phạm vi.

Kiểm tra tiêu đề ứng dụng và view đang chọn. Một view mặc định có thể chứa bộ lọc từ lần trước; trước khi tìm, xem và xóa những điều kiện không phù hợp hoặc trở về view chuẩn theo khả năng ứng dụng.

### Bước 2 — Bắt đầu bằng một định danh có độ tin cậy cao

Nếu có mã BP hoặc supplier/customer, nhập đúng trường tương ứng. Không nhập mã supplier vào trường BP với giả định số luôn giống nhau.

Nếu chưa biết mã, dùng một phần tên và thêm dấu hiệu phân biệt như thành phố, quốc gia, search term hoặc nhóm dữ liệu mà ứng dụng hỗ trợ. Với thông tin định danh khác, phải dùng đúng trường và quy tắc dữ liệu đã được xác nhận.

Tránh nhập cùng lúc quá nhiều điều kiện chưa chắc chắn. Nếu tên được viết tắt hoặc có nhiều cách viết, điều kiện quá chặt dễ làm mất đối tượng cần tìm.

### Bước 3 — Thêm bộ lọc có mục đích

Mở **Adapt Filters**, **Filters** hoặc chức năng tương ứng nếu có. Chọn những trường cần để thu hẹp:

- Loại đối tượng hoặc vai trò phù hợp.
- Quốc gia, thành phố hoặc thuộc tính phân biệt.
- Company code, purchasing organization hoặc sales area nếu ứng dụng và loại đối tượng có hỗ trợ.
- Trạng thái chặn hoặc thông tin hiệu lực khi cần và được cung cấp.

Không phải ứng dụng BP nào cũng có mọi bộ lọc tổ chức. Nếu trường cần dùng không có, tra danh sách chuyên biệt hoặc mở chi tiết để kiểm tra. Không coi việc chọn “supplier” là đã lọc đúng purchasing organization hoặc company code.

### Bước 4 — Thực thi và đọc kết quả

Chọn **Go**, **Search** hoặc thao tác thực thi tương ứng khi ứng dụng yêu cầu. Sau đó kiểm tra:

- Giá trị điều kiện đã hiển thị đúng chưa.
- Có giới hạn kết quả hoặc thông báo chưa tải hết không.
- Dòng kết quả có mã, tên và thuộc tính đủ để phân biệt không.
- Cột cần so sánh có thể thêm qua phần thiết lập bảng không.

Nếu số dòng quá lớn, thêm một điều kiện đáng tin cậy. Nếu bằng không, nới từng điều kiện có kiểm soát để biết điều kiện nào loại đối tượng, không xóa tất cả rồi chọn dòng đầu tiên.

### Bước 5 — Mở chi tiết và xác nhận dùng được trong ngữ cảnh

Đối chiếu tối thiểu mã, tên và một thuộc tính phân biệt. Sau đó xác nhận dữ liệu tổ chức và chức năng cần cho nghiệp vụ:

- Nhà cung cấp cần mua hàng: phạm vi dữ liệu mua thích hợp.
- Nhà cung cấp cần hóa đơn: dữ liệu kế toán trong company code liên quan.
- Khách hàng cần bán: phạm vi dữ liệu bán và các bên có trách nhiệm trên giao dịch theo thiết kế.
- Các trường hợp: trạng thái chặn hoặc giới hạn sử dụng có liên quan.

Việc tra cứu không bao gồm tự sửa dữ liệu chủ để “làm cho dùng được”. Nếu thiếu dữ liệu, ghi nhận đối tượng, phạm vi và thông báo cụ thể cho người phụ trách.

## 4. Tìm và lọc vật tư trên SAP Fiori

### Bước 1 — Chọn ứng dụng phù hợp và kiểm tra view hiện tại

Mở ứng dụng product/material master hoặc danh sách vật tư đã được cấp. Tên có thể chứa “Product” hoặc “Material” tùy ứng dụng; kiểm tra đối tượng và phạm vi thực tế thay vì suy từ một từ trong tên.

Nếu ứng dụng có cả tạo/sửa, tiếp tục ở chế độ xem để tra cứu. Nút lưu dữ liệu chủ không phải nút lưu view tìm kiếm.

### Bước 2 — Tìm mã hoặc mô tả có quy cách

Nếu biết mã, dùng đúng mã hoặc value help. Nếu tìm theo mô tả, kết hợp phần tên với quy cách như kích thước, vật liệu, cấp chất lượng hoặc mã nhà sản xuất khi có trường và dữ liệu tương ứng.

Ví dụ, “bu lông” có thể trả về nhiều quy cách. “M8 × 30” và “M8 × 40” không phải hai mô tả có thể thay thế chỉ vì phần đầu giống nhau.

### Bước 3 — Thu hẹp theo thuộc tính và tổ chức

Các tiêu chí có thể gồm material/product type, material/product group, plant, đơn vị cơ sở hoặc trạng thái theo khả năng ứng dụng. Kiểm tra bộ lọc nào tác động tới dữ liệu chung và bộ lọc nào tác động tới dữ liệu theo plant.

Nếu plant không có ở filter bar, mở chi tiết để kiểm tra phần dữ liệu plant hoặc chọn công cụ danh sách hỗ trợ phạm vi đó. Không coi danh sách chung của vật tư là bằng chứng đã có dữ liệu cho mọi plant.

### Bước 4 — So sánh trước khi chọn

Những thông tin cần đối chiếu tùy nghiệp vụ:

| Mục đích sử dụng | Thông tin cần kiểm tra |
|---|---|
| Mua tồn kho | Mã, quy cách, đơn vị, dữ liệu mua và dữ liệu định giá cần thiết |
| Sản xuất | Mã và quy cách, plant, dữ liệu hoạch định/sản xuất cần cho bước được giao |
| Bán hàng | Mã, quy cách, đơn vị và dữ liệu bán trong phạm vi liên quan |
| Logistics | Đơn vị, plant/kho và đặc tính xử lý phù hợp; tồn thực tế xem ở chức năng tồn kho thích hợp |
| Đối chiếu kế toán | Dữ liệu định giá trong phạm vi cần dùng; không lấy mô tả làm tiêu chí xác định tài khoản duy nhất |

Tìm thấy material master không chứng minh đang có tồn hoặc đủ lượng sẵn sàng sử dụng. Phải tra tồn, loại tồn và khả năng đáp ứng theo nghiệp vụ riêng khi cần.

## 5. Lưu và gọi lại view tìm kiếm trên Fiori

### 5.1. Kiểm tra ứng dụng hỗ trợ lưu gì

Một số ứng dụng có một view lưu cả bộ lọc và thiết lập bảng; ứng dụng khác tách view cho filter bar và bảng. Có ứng dụng không cung cấp khả năng lưu này.

Trước khi lưu, xác định các thiết lập cần giữ:

- Điều kiện lọc và giá trị.
- Các trường lọc được hiển thị.
- Cột, thứ tự, sắp xếp hoặc nhóm của bảng nếu được hỗ trợ.
- Phạm vi cá nhân hoặc dùng chung.

Hướng dẫn SAP về view minh họa thao tác Select View → Save As, cùng các tùy chọn như mặc định, công khai hoặc tự áp dụng khi ứng dụng hỗ trợ. Không phải mọi tùy chọn đều xuất hiện cho mọi người dùng. [SAP Help — Saving Your List Settings and Filters](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/abd1d2d94b20466ba744fbdac355bd8a/e368c635b2144e4aac479234ebea530f.html).

### 5.2. Quy trình lưu view cá nhân

1. Chạy bộ lọc và xác minh kết quả đã đúng mục đích.
2. Điều chỉnh các cột cần so sánh nếu muốn lưu cùng và ứng dụng hỗ trợ.
3. Mở bộ chọn view hoặc biến thể, chọn **Save As** hay thao tác tương đương.
4. Đặt tên mô tả rõ đối tượng và phạm vi, chẳng hạn `NCC_HN_VN01` hoặc `VT_M8_HN01` nếu quy tắc tên cho phép.
5. Để phạm vi cá nhân theo nhu cầu. Chỉ tạo view dùng chung khi đó là mục đích và bạn có quyền phù hợp; kiểm tra người khác bị ảnh hưởng thế nào.
6. Chọn mặc định hoặc tự chạy chỉ khi cần và hiểu tác động.
7. Xác nhận lưu view, phân biệt với nút lưu dữ liệu chủ.

Tên view không phải bằng chứng đã lưu đúng điều kiện. Nếu tên ghi HN01 nhưng điều kiện plant đang trống, view vẫn có thể trả dữ liệu rộng hơn tên gọi.

### 5.3. Kiểm tra sau khi lưu

Chuyển về view khác hoặc mở lại ứng dụng, chọn view vừa tạo, rồi kiểm tra điều kiện và cột được khôi phục. Chọn Go nếu ứng dụng chưa tự thực thi. Xác minh rằng đối tượng mẫu đã biết vẫn xuất hiện và đối tượng không phù hợp được loại theo đúng điều kiện.

Một view lưu **cách chọn**, không đóng băng tập dữ liệu. Kết quả có thể thay đổi khi dữ liệu chủ, quyền hoặc phạm vi hệ thống thay đổi. Số dòng bằng lần trước không phải điều kiện bắt buộc để kết luận view còn đúng.

Nếu đã sửa điều kiện của một view, nhiều ứng dụng có dấu hiệu như dấu `*` cạnh tên để báo thiết lập chưa lưu. Kiểm tra ý nghĩa giao diện của ứng dụng, rồi chọn lưu đè view cá nhân hoặc Save As tạo bản riêng theo mục đích.

## 6. Tìm đối tác và vật tư trên SAP GUI

### 6.1. Dùng F4/search help đúng cách

Trong một trường mã có hỗ trợ, đặt con trỏ vào trường và nhấn **F4** hoặc chọn biểu tượng input help. Hệ thống có thể cho chọn tab/đường tìm trước, sau đó nhập điều kiện.

Search help là cơ chế hỗ trợ đầu vào cho trường, có thể cung cấp nhiều đường tìm. Vì thế chọn đúng đường theo tên, thuộc tính hoặc phạm vi là một phần của thao tác, không phải mọi lần F4 đều ra cùng danh sách. [SAP Help — Search Helps](https://help.sap.com/saphelp_SCM700_ehp02/helpdata/en/cf/21ee2b446011d189700000e8322d00/content.htm?no_cache=true).

Quy trình thực hành:

1. Chọn đường tìm phù hợp với thông tin đang biết.
2. Nhập một số tiêu chí có độ tin cậy cao.
3. Nếu trường hỗ trợ ký tự đại diện, dùng ví dụ `AN*` cho tên bắt đầu bằng AN hoặc `*M8*` cho mô tả chứa M8; đọc hướng dẫn trường nếu không rõ.
4. Thực thi tìm kiếm.
5. Xem mã, mô tả và cột phân biệt; kiểm tra giới hạn số kết quả nếu có.
6. Chọn dòng đúng để trả mã về trường gốc.
7. Mở phần chi tiết hoặc bước hiển thị để kiểm tra thêm phạm vi tổ chức.

Nếu cần mô tả ý nghĩa của trường hoặc quy tắc nhập, F1/help của trường có thể cung cấp thông tin khác với F4. F1 không thay thế thao tác tìm giá trị.

### 6.2. Tra cứu đối tác

Trên S/4HANA có giao dịch BP trong những môi trường hỗ trợ, mở BP và bảo đảm dùng chế độ hiển thị khi tra cứu. Chọn loại đối tượng/đường tìm được cung cấp, nhập mã hoặc tên và điều kiện phân biệt, thực thi rồi mở kết quả.

Sau khi tìm được, kiểm tra vai trò và dữ liệu tổ chức cần thiết. Không coi tên đối tác trong kết quả là bằng chứng nó dùng được làm supplier ở mọi purchasing organization hoặc làm customer ở mọi sales area.

Trên ECC hoặc giải pháp quản trị dữ liệu khác, sử dụng chức năng hiển thị customer/vendor đã được tổ chức cung cấp. Nếu chưa rõ giao dịch phù hợp, xác minh menu hoặc hướng dẫn của hệ thống thay vì chuyển sang tạo mới vì không tìm thấy.

BP có khả năng duy trì dữ liệu ngoài tra cứu. Không dùng Save trên đối tác chỉ để ghi nhớ điều kiện tìm; nếu cần lưu tìm kiếm, phải dùng chức năng dành riêng cho tìm kiếm hoặc biến thể khi có.

### 6.3. Tra cứu vật tư bằng MM03

Trong hệ thống hỗ trợ:

1. Mở **MM03 — Display Material**.
2. Nhập mã đã biết, hoặc dùng F4 ở trường Material để tìm theo đường được cung cấp.
3. Chọn vật tư sau khi đối chiếu mã và mô tả/quy cách.
4. Chọn view dữ liệu cần xem.
5. Nhập organizational levels theo view yêu cầu, chẳng hạn plant hoặc phạm vi bán; không phải view nào cũng yêu cầu cùng cấp tổ chức.
6. Kiểm tra đơn vị, quy cách, dữ liệu chức năng và trạng thái liên quan.

SAP mô tả MM03 là chức năng hiển thị vật tư, với dữ liệu tổ chức và các view phục vụ bộ phận khác nhau. Việc đủ dữ liệu cho một bước cần được đánh giá theo nghiệp vụ, không chỉ theo việc mã tồn tại. [SAP Learning — Creating Material Master Records for Purchasing](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-material-master-records-for-purchasing).

### 6.4. Dùng danh sách vật tư khi cần so sánh nhiều mã

Trong các hệ thống có **MM60 — Materials List**, có thể chọn theo những tiêu chí như mã, plant, material type, material group hoặc người tạo. Danh sách giúp đối chiếu nhiều mã trước khi mở chi tiết. [SAP Help — Materials List](https://help.sap.com/docs/SAP_ERP/4e5299fdbcc34b2eb3c877efcc995105/5c9ccf535b804808e10000000a174cb4.html).

Chỉ nhập các trường thực sự có trên màn hình và được ứng dụng hỗ trợ. Nếu cần tìm theo mô tả mà màn hình chọn chính không có trường đó, dùng search help của mã hoặc công cụ tìm thích hợp, không nhập mô tả vào trường mã rồi suy kết quả sai.

Sau khi chạy danh sách, dùng sắp xếp và bộ lọc bảng nếu có để so sánh các mã. Phải giữ rõ điều kiện ở màn hình chọn và điều kiện thêm tại bảng, vì chúng có thể thuộc các thiết lập lưu khác nhau.

## 7. Lưu biến thể trên GUI: phân biệt ba cơ chế

| Cơ chế | Thường giữ gì? | Không nên mặc định |
|---|---|---|
| Search help/F4 | Hỗ trợ chọn giá trị cho trường; có thể có tính năng riêng tùy màn hình | Mọi F4 đều cho lưu bộ điều kiện tìm như selection variant |
| Selection variant | Giá trị và thiết lập lựa chọn trên màn hình chọn của chương trình hỗ trợ | Tự lưu bố cục mọi bảng kết quả hoặc dùng được cho chương trình khác |
| ALV layout | Cột, thứ tự, sắp xếp, nhóm và một số thiết lập bảng tùy ALV | Luôn khôi phục toàn bộ điều kiện truy xuất ở màn hình chọn |

### 7.1. Lưu selection variant khi chương trình hỗ trợ

Ở một báo cáo hoặc danh sách có cơ chế variant:

1. Về màn hình lựa chọn, đặt các điều kiện cần tái dùng.
2. Thực thi thử và kiểm tra kết quả; quay lại màn hình lựa chọn.
3. Dùng chức năng **Save as Variant**, **Save Variant** hoặc menu tương ứng.
4. Nhập tên, mô tả theo quy tắc dự án và xem các thuộc tính được cung cấp.
5. Kiểm tra những trường nào được lưu, trường nào chỉ hiển thị hoặc có cơ chế đặc biệt.
6. Lưu, thoát về đầu hoặc chọn một biến thể khác, sau đó gọi lại và đối chiếu từng điều kiện.
7. Thực thi lại để xác nhận mục đích tìm vẫn được đáp ứng.

Tài liệu SAP mô tả selection variant như cách lưu những tiêu chí lặp lại trong chương trình có hỗ trợ, với tên và mô tả riêng. Chức năng cụ thể gắn với chương trình, không phải khả năng áp cho mọi màn hình GUI. [SAP Help — Saving Selection Variants](https://help.sap.com/docs/SAP_ERP/9d59d0a6bdd14004adc69f4367d36a50/2c24bd534f22b44ce10000000a174cb4.html?version=6.17.latest).

Nếu màn hình tìm BP hoặc hộp F4 không có chức năng này, không cố lưu bằng nút Save dữ liệu chủ. Chọn một danh sách tra cứu có hỗ trợ variant, dùng ứng dụng Fiori có view phù hợp hoặc ghi lại bộ tiêu chí để nhập lại trong phạm vi bài thực hành. Cần nêu đúng phần đã lưu được và phần chưa được hỗ trợ.

### 7.2. Lưu ALV layout nếu cần bố cục so sánh

Trên bảng có hỗ trợ, chọn chức năng đổi layout, thêm cột cần xem, sắp xếp hoặc đặt bộ lọc bảng. Dùng Save Layout theo khả năng chương trình và kiểm tra phạm vi user-specific/global nếu có.

Sau khi gọi lại, xác minh cột và bộ lọc bảng. Nếu selection variant và layout tách nhau, ghi rõ cần gọi cả hai. Một layout có tên “HN01” nhưng màn hình chọn plant trống có thể chỉ thay đổi cách hiển thị, không làm tập dữ liệu trở thành HN01 như người dùng tưởng.

### 7.3. Không suy quyền và phạm vi lưu từ một hệ thống khác

Selection variant, layout và Fiori view có cơ chế sở hữu, chia sẻ và quản lý khác nhau. Không giả định tất cả đều cá nhân hoặc đều được vận chuyển tự động từ môi trường thử sang vận hành.

Nếu lưu dùng chung, cần tên rõ nghĩa và trách nhiệm quản lý. Không ghi đè biến thể chung chỉ để phục vụ một lần tìm riêng. Với thay đổi cá nhân, dùng bản riêng và xác minh nó không làm thay đổi thiết lập của nhóm.

## 8. Bài thực hành có dữ liệu mẫu

Các mã và tên sau là giả lập. Người hướng dẫn cần cung cấp các bản ghi tương ứng hoặc ánh xạ sang dữ liệu được phép dùng trong môi trường học. Không tạo hoặc sửa dữ liệu chủ để thực hiện bài tìm kiếm này.

### 8.1. Tập đối tác

| Mã BP | Mã supplier | Tên | Thành phố | Phạm vi dữ liệu liên quan |
|---|---|---|---|---|
| BP1001 | SUP2001 | Cơ khí An Phát | Hà Nội | Có dữ liệu mua P100 và kế toán VN01 theo ca học |
| BP1002 | SUP2002 | Cơ khí An Phát Miền Nam | TP. Hồ Chí Minh | Có dữ liệu mua P200 và kế toán VN02 theo ca học |
| BP1003 | SUP2003 | Thiết bị An Phát | Hà Nội | Có dữ liệu mua P100 và kế toán VN01 theo ca học |

Giả định các bản ghi không có trạng thái chặn liên quan ở phạm vi bài. Không dùng tên hoặc thành phố làm khóa duy nhất.

**Nhiệm vụ:** Tìm nhà cung cấp “Cơ khí An Phát” ở Hà Nội, dùng cho P100 và VN01. Mở chi tiết để xác nhận. Lưu cách tìm dưới tên dễ hiểu khi ứng dụng/chương trình hỗ trợ, rồi gọi lại.

**Tự đối chiếu:** Tìm “An Phát” có thể trả nhiều ứng viên. Thành phố Hà Nội loại BP1002, nhưng vẫn còn BP1001 và BP1003. Tên đầy đủ và dữ liệu tổ chức giúp xác nhận **BP1001 / SUP2001**. Cần giữ riêng hai mã vì chúng cố ý không giống nhau trong dữ liệu học.

Nếu ứng dụng không lọc được P100 hoặc VN01 ngay trong danh sách, phải kiểm tra trong chi tiết trước khi kết luận. View lưu bộ lọc tên/thành phố không tự thay thế bằng chứng dữ liệu tổ chức.

### 8.2. Tập vật tư

| Mã vật tư | Mô tả | Đơn vị cơ sở | Plant có dữ liệu trong ca | Trạng thái theo ca |
|---|---|---|---|---|
| MAT-M830 | Bu lông M8 × 30 inox | Cái | HN01 | Đáp ứng bước mua được giao |
| MAT-M840 | Bu lông M8 × 40 inox | Cái | HN01 | Đáp ứng bước mua được giao |
| MAT-M830-H | Bu lông M8 × 30 inox | Hộp | DN01 | Không có dữ liệu HN01 theo ca |

**Nhiệm vụ:** Tìm vật tư bu lông M8 × 30 inox dùng đơn vị cơ sở cái tại HN01. So sánh ứng viên, mở dữ liệu cần thiết và lưu bộ lọc hoặc variant phù hợp. Sau đó chuyển sang tìm M8 × 40 rồi gọi lại thiết lập ban đầu.

**Tự đối chiếu:** Mã cần chọn là **MAT-M830**. MAT-M840 khác chiều dài; MAT-M830-H khác đơn vị cơ sở và plant trong ca. Tìm theo “M8” hoặc mô tả chưa đủ phân biệt. Khi gọi lại view/variant, phải kiểm tra cả quy cách, đơn vị và plant được lưu hay còn phải xác minh trong chi tiết.

Không đổi hộp thành cái chỉ bằng cách chọn vật tư khác. Nếu nghiệp vụ thực tế sử dụng đơn vị đặt mua khác đơn vị cơ sở, phải xác minh quy đổi trên đúng vật tư và quy trình.

### 8.3. Bằng chứng hoàn thành

Bài thực hành đạt khi người học cung cấp được:

- Ứng dụng/giao dịch, môi trường và loại đối tượng đã tìm.
- Điều kiện tìm, phạm vi tổ chức và lý do chọn các điều kiện.
- Mã đối tác và vật tư đúng với dữ kiện, kèm thuộc tính phân biệt.
- Tên view/selection variant/layout đã lưu và cơ chế đã sử dụng.
- Kết quả gọi lại cho thấy các thiết lập cần thiết được khôi phục, cùng phần nào vẫn phải kiểm tra thủ công.

Không yêu cầu số kết quả luôn cố định trong một môi trường có dữ liệu thay đổi. Điều cần chứng minh là điều kiện và đối tượng mẫu được xử lý đúng, không phải một ảnh danh sách không có ngữ cảnh.

## 9. Khi tìm không ra hoặc kết quả không như mong đợi

| Hiện tượng | Cần kiểm tra | Cách xử lý tiếp |
|---|---|---|
| Không có kết quả | Đúng loại đối tượng, mã, view mặc định và các điều kiện đang giữ lại chưa | Bỏ từng điều kiện chưa chắc, dùng mã chuẩn hoặc tìm trong công cụ chuyên biệt |
| Tên gần đúng nhưng không ra | Toán tử tìm, ngôn ngữ mô tả, viết tắt, dấu và quy tắc tìm của trường | Thử phần tên đáng tin hơn và một thuộc tính phân biệt |
| Biết mã có nhưng không thấy trong value help | Điều kiện ngữ cảnh, trạng thái, tổ chức và quyền | Tra ở dữ liệu chủ thích hợp; ghi thông tin cho nhóm phụ trách nếu vẫn không rõ |
| Thấy vật tư nhưng không mở được dữ liệu plant | Đúng plant, dữ liệu view và quyền | Ghi nhận phạm vi thiếu hoặc thông báo; không tạo mã trùng |
| Người khác có kết quả khác | Hệ thống, client/tenant, quyền, view, điều kiện và thời điểm | So sánh cùng phạm vi trước khi kết luận dữ liệu mất |
| Lưu layout nhưng mất điều kiện | Đã dùng layout thay cho selection variant hay chưa | Lưu và gọi cơ chế đúng cho màn hình lựa chọn |
| Gọi view mà chưa có dữ liệu | View có tự áp dụng hay còn cần Go | Kiểm tra điều kiện rồi thực thi |
| Kết quả quá nhiều hoặc bị giới hạn | Tìm quá rộng, thiếu phạm vi hoặc giới hạn hit list | Thu hẹp bằng trường có ý nghĩa; không chọn theo thứ tự dòng |
| View tên đúng nhưng kết quả sai phạm vi | Nội dung thật của filter, cột và các điều kiện ẩn | Đối chiếu, sửa bản cá nhân hoặc tạo view mới có mô tả đúng |

Không có kết quả là một quan sát cần giải thích, chưa phải căn cứ để tạo BP hoặc vật tư mới. Việc tạo trùng dữ liệu chủ có thể ảnh hưởng chứng từ, công nợ và đối chiếu về sau.

## 10. Những nguyên tắc cần giữ khi tra cứu để làm functional

Một kết quả tìm kiếm đáng tin cần đúng mã, đúng thuộc tính và đúng phạm vi nghiệp vụ. Mô tả giống nhau chỉ là dấu hiệu tìm, không thay thế định danh. Mã tồn tại ở cấp chung chưa chứng minh đủ dữ liệu mua, bán, sản xuất hoặc kế toán tại nơi sử dụng.

View và variant giúp lặp lại cách tìm; chúng không lưu một bản sao bất biến của dữ liệu và không cấp thêm quyền. Sau khi lưu phải gọi lại để kiểm chứng những gì thực sự được giữ. Khi chuyển đối tượng tìm được vào đơn, lệnh hoặc hóa đơn, tiếp tục kiểm tra ngữ cảnh của giao dịch để tránh một lựa chọn đúng ở màn hình tra cứu trở thành lựa chọn sai ở bước nghiệp vụ.