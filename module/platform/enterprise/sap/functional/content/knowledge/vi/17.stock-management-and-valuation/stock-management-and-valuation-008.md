# Kiểm kê, ghi chênh lệch và phê duyệt điều chỉnh tồn kho

## 1. Mục tiêu và kết quả cần đạt

Kiểm kê không phải thao tác nhập một số mới để số tồn trên màn hình giống số kho báo. Một điều chỉnh hợp lệ phải chứng minh đã đếm đúng đối tượng, so sánh với tồn sổ tại đúng mốc, giải thích chênh lệch, có quyết định đúng thẩm quyền và hạch toán đúng lượng/giá trị.

Trong SAP, cần phân biệt ít nhất bốn việc:

1. Tạo chứng từ và xác lập phạm vi kiểm kê.
2. Ghi kết quả đếm, hoặc đếm lại khi cần.
3. Xem xét và phê duyệt chênh lệch theo quy định của tổ chức.
4. Post inventory differences để cập nhật tồn và kế toán.

Lưu kết quả đếm chưa đồng nghĩa đã điều chỉnh tồn. Một người dùng nằm trong tolerance kỹ thuật cũng chưa mặc nhiên được phê duyệt mọi chênh lệch về mặt nghiệp vụ.

Bài này giúp bạn:

- Xác định đúng material, plant, storage location, stock type và các khóa tồn liên quan.
- Phân biệt posting block với freeze book inventory.
- Lập mốc kiểm kê và kiểm soát giao dịch phát sinh giữa lúc đếm và lúc nhập dữ liệu.
- Nhập đúng đơn vị, batch/serial và trường hợp đếm bằng 0.
- Phân biệt sửa lỗi nhập liệu với một lần recount thực sự.
- Tính lượng chênh, giá trị dự kiến và các chỉ tiêu tổng mà không bù trừ che sai lệch.
- Tách người đếm, người kiểm tra, người duyệt và người có quyền post theo thiết kế.
- Đối chiếu physical inventory document, material document và accounting document.
- Kiểm chứng tolerance, phân quyền, workflow hoặc kiểm soát quy trình của môi trường thực tế.
- Xử lý sai lệch, timeout, kỳ hạch toán và tích hợp EWM mà không tạo điều chỉnh trùng.

Các mã và số liệu trong bài là bộ minh họa độc lập dùng để học. Chúng không mô tả việc đã chạy kiểm kê trên một hệ thống cụ thể. Trước thực hành, phải ánh xạ mã thật và sử dụng môi trường đào tạo/kiểm thử đã được phép.

## 2. Từ số đếm đến số điều chỉnh

### 2.1. Ba con số khác nhau

| Khái niệm | Ý nghĩa | Điều cần tránh |
|---|---|---|
| Book quantity phục vụ PI | Lượng sổ mà chứng từ kiểm kê dùng làm căn cứ so sánh | Không mặc định là lượng hiện tại trên mọi báo cáo |
| Counted quantity | Lượng thực đếm theo phạm vi và mốc đã xác lập | Không sửa thành lượng sổ để hết chênh |
| Difference quantity | Chênh lệch được xác định theo quy ước và xử lý của hệ thống | Không nhập số chênh vào ô số đếm |

Trong bài, quy ước tính minh họa là:

**Chênh lượng = số đếm được chấp nhận − số sổ tại mốc kiểm kê.**

Ví dụ book 100 EA, đếm96 EA thì chênh−4 EA. Đây là thiếu4, không phải đếm4. Nếu người nhập ghi4 vào trường Counted Quantity, hệ thống có thể hiểu chỉ còn4 và tạo thiếu96.

Các ứng dụng có thể hiển thị dấu hoặc cột “shortage/excess” khác nhau. Khi kiểm thử, xác nhận ngữ nghĩa trường và hướng tác động trên chứng từ; không chép dấu âm/dương máy móc giữa hai màn hình.

### 2.2. Nhập count và post difference không giống nhau

Một tiến trình đơn giản:

**Chuẩn bị → tạo PI document → đếm → nhập count → phân tích/recount → phê duyệt → post difference → đối chiếu.**

Khi nhập count, hệ thống lưu bằng chứng số đếm và có thể tính chênh lệch. Bước post difference mới tạo tác động điều chỉnh lượng và các bút toán giá trị khi stock được định giá. SAP mô tả việc post differences tạo material document và accounting document tương ứng. Xem [SAP Help — Physical Inventory Analysis](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/3061bd534f22b44ce10000000a174cb4.html).

Không gọi một nút “Post” ở màn hình nhập count là đã post chênh lệch nếu chức năng đó chỉ lưu count. Phải đọc trạng thái count và difference posted, rồi kiểm tra chứng từ theo sau.

### 2.3. Kiểm kê không tự xác định nguyên nhân

Đếm lại xác nhận thực tế có96 thay vì100 không đủ chứng minh ai gây ra thiếu4. Nguyên nhân có thể là sai đơn vị, hàng ở vị trí khác, giao dịch chưa ghi, nhập nhầm batch, thất thoát thật hoặc chênh lệch thời điểm.

Reason code phải dựa trên bằng chứng. Có thể ghi “chờ xác minh nguyên nhân” nếu quy trình cho phép, nhưng không gán “trộm cắp” hoặc lỗi cá nhân chỉ vì có shortage.

Phê duyệt điều chỉnh xác nhận cách xử lý số dư theo thẩm quyền; điều tra nguyên nhân và hành động khắc phục có thể còn tiếp tục. Hai việc phải có liên kết, không xóa chênh lệch khỏi lịch sử sau khi điều chỉnh.

## 3. Xác định phạm vi kiểm kê

### 3.1. Không chỉ có mã vật tư

Một item kiểm kê cần được hiểu trong stock key thích hợp:

- Material/product.
- Plant và storage location đối với phạm vi MM-IM.
- Stock type: unrestricted-use, quality inspection, blocked hoặc biến thể được hỗ trợ.
- Batch, valuation type và serial khi có.
- Special stock, owner/vendor/customer/project/sales order theo mô hình.
- Warehouse/bin/HU trong phạm vi WM/EWM.
- Đơn vị cơ sở, đơn vị đếm và hệ số quy đổi.
- Mốc ngày giờ và kỳ.

Một vật tư ở hai batch có thể có tổng lượng đúng nhưng từng batch sai. Một pallet của bên khác nằm trong kho không tự là tồn sở hữu của công ty. Không bù một lượng thừa ở stock key này cho lượng thiếu ở stock key khác chỉ vì cùng mã material.

### 3.2. MM-IM và EWM là hai phạm vi cần phân biệt

| Phạm vi | Cách xác định đối tượng | Chứng từ/điểm cần đối chiếu |
|---|---|---|
| MM-IM | Plant/storage location và stock key của material | PI document, count, difference, material/FI documents |
| EWM | Product/bin/HU và các khóa tồn kho tương ứng | EWM PI, count/recount, Difference Analyzer, đồng bộ ERP |
| WM hoặc hệ thống kho khác | Theo mô hình triển khai | Chứng từ kho và liên kết điều chỉnh MM/FI |
| Bảng tính/thiết bị đếm bên ngoài | Danh sách và định danh phải ánh xạ | Import count, kiểm tra trùng, log và trạng thái SAP |

Không tạo một PI adjustment MM riêng cho cùng chênh lệch đã được EWM gửi về. Phải xác định hệ thống nào làm nguồn quản lý kiểm kê và hệ thống nào ghi tác động kế toán.

SAP mô tả physical inventory trong MM ở cấp storage location và tách own stock/special stock theo phạm vi chứng từ. Một số trạng thái như stock in transfer không được kiểm kê theo luồng MM thông thường nêu trong tài liệu. Khi gặp chúng, cần xử lý luồng hàng đang đi và chọn cách đối chiếu phù hợp; không chuyển trạng thái tùy ý chỉ để đưa vào phiếu đếm. Xem [SAP Help — Physical Inventory](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/1e61bd534f22b44ce10000000a174cb4.html).

### 3.3. Đếm đủ phạm vi

Trước khi phát hành phiếu, kiểm tra:

1. Những kho/khu vực nào nằm trong phạm vi.
2. Vật tư ở khu staging, receiving, shipping, returns, quality và blocked đã được xử lý thế nào.
3. Hàng đi đường và chứng từ GI/GR chưa hoàn tất.
4. Hàng ký gửi, hàng bên ngoài và hàng thuê gia công.
5. Pallet/bao bì hoặc hàng không có nhãn.
6. Batch/serial và hàng cùng mã nhưng khác trạng thái.
7. Những mặt hàng số sổ0 và những vị trí tưởng là trống.
8. Phiếu kiểm kê khác đang mở để không đếm hoặc post trùng.

Một danh sách chỉ gồm dòng có tồn dương có thể bỏ sót hàng thực nằm ở nơi hệ thống đang bằng0. Đánh giá phương pháp kiểm kê theo vùng/bin hoặc product được hỗ trợ để có độ bao phủ phù hợp; không tự tạo một phiếu nhập tồn dương rời rạc cho hàng phát hiện ngoài danh sách.

### 3.4. Chọn phương pháp kiểm kê

SAP có các cách như periodic, continuous, cycle counting và sampling theo phạm vi sản phẩm. Bài tập trung vào chuỗi count–recount–difference, không yêu cầu cấu hình toàn bộ phương pháp.

Nếu dùng cycle counting, tần suất dựa trên chỉ báo và cấu hình, không phải cứ phát sinh chênh lệch thì giảm/đổi chỉ báo để hoãn kiểm kê. Nếu dùng annual count, có kế hoạch vùng đếm và kiểm soát hoạt động kho. Nếu dùng sampling, không lấy tùy vài SKU rồi kết luận số dư toàn kho đúng; đó là một thiết kế riêng.

Bằng chứng kế hoạch phải ghi ai chịu trách nhiệm, ngày/mốc, phạm vi, phương pháp, cách xử lý giao dịch đang dở và thời hạn hoàn tất post difference.

## 4. Chốt mốc: posting block và freeze book inventory

### 4.1. Hai kiểm soát có mục tiêu khác nhau

| Kiểm soát | Mục tiêu | Không được suy ra |
|---|---|---|
| Posting block | Ngăn các goods movement thuộc phạm vi khóa theo thiết kế khi kiểm kê | Không mặc định đã đóng băng mọi tồn sổ hay khóa mọi thao tác kho |
| Freeze book inventory | Giữ cơ sở book quantity của PI document tại mốc đã xác định | Không tự cấm mọi GR/GI phát sinh sau đó |
| Dừng hoạt động vật lý vùng đếm | Ngăn hàng di chuyển khi đang đếm | Không chứng minh mọi giao dịch hệ thống đã bị chặn |
| Nhật ký cut-off | Theo dõi các giao dịch quanh mốc | Không thay thế count hoặc phê duyệt |

Ứng dụng Create Physical Inventory Documents có lựa chọn posting block và freeze book inventory theo sản phẩm/release. Phải đọc trạng thái thực tế sau lưu và kiểm tra cơ chế được hỗ trợ, không chỉ đánh dấu theo thói quen. Xem [SAP Help — Create Physical Inventory Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/41fb067a30f94279ab5f5f299f02f615.html).

Một checkbox freeze không đồng nghĩa hàng đã ngừng di chuyển. Một biển “đang kiểm kê” ở cửa kho không chứng minh hệ thống chặn được user/API.

### 4.2. Ca chính dùng không có giao dịch xen giữa

Để tập trung vào count/recount/phê duyệt, bộ dữ liệu chính của bài giả định:

- Chốt mốc lúc09:00 ngày20/06/2026, giờ Việt Nam.
- Vùng đếm được kiểm soát để không có hàng di chuyển trong khoảng đếm.
- Cơ chế giữ book quantity và khóa/kiểm soát post được xác nhận phù hợp.
- Không có GR/GI, chuyển kho, đảo hoặc thay giá xen giữa mốc và post difference.
- Price control S và giá chuẩn ổn định trong ca chính.
- Các nhánh không freeze hoặc có giao dịch sau mốc sẽ được xét riêng.

Không dùng bảng số của ca này để đánh giá một môi trường vẫn có hàng ra/vào liên tục chưa được đối chiếu cut-off.

### 4.3. Ví dụ freeze có giao dịch sau thời điểm đếm

Ca độc lập:

1. Book tại mốc count:100 EA.
2. Đếm thực tại mốc:90 EA.
3. Freeze giữ book của PI document100.
4. Sau thời điểm đếm, một GR hợp lệ20 EA được ghi vào live stock.
5. Live book trước điều chỉnh là120 EA.

Chênh đúng của mốc kiểm kê là90 −100 =−10 EA. Nếu post−10 sau GR20, live stock sẽ còn110 EA, phù hợp90 đã đếm +20 nhận sau mốc, trong giả định không có sự kiện khác.

Không sửa counted quantity thành110 nếu số đếm90 là đúng tại mốc được chấp nhận. Cũng không lấy90 so với live book 120 để ghi thiếu30; làm vậy trừ cả20 EA hợp lệ mới nhận.

SAP sử dụng ví dụ freeze100, count 90 và GR20 để giải thích vì sao cần giữ cơ sở book quantity của PI document. Xem [SAP Help — Freezing the Book Inventory Balance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/91b21005dded4984bcccf4a69ae1300c/4561bd534f22b44ce10000000a174cb4.html).

### 4.4. Nếu không freeze và vẫn cho giao dịch

Cần xác định hệ thống lấy book quantity khi nào và quy tắc liên quan count date/posting date. Không tự cộng trừ các phiếu dựa trên ngày in trên giấy; phải đối chiếu chứng từ đã post, thời điểm vật lý và kỳ.

Một quy trình vận hành kho đang chạy cần nhật ký:

| Trường | Nội dung |
|---|---|
| Số chứng từ | Material/delivery/warehouse document thật |
| Thời điểm vật lý | Hàng qua ranh giới đếm lúc nào |
| Thời điểm post | Backend ghi nhận lúc nào |
| Material/stock key | Đúng SKU/batch/type/owner |
| Số lượng và đơn vị | Có quy đổi |
| Thuộc trước hay sau mốc | Căn cứ phân loại |
| Cách xử lý | Đã đưa vào count/book/cut-off thế nào |
| Người kiểm tra | Danh tính và thời điểm xác nhận |

Nếu chưa giải thích được giao dịch xen giữa, giữ item ở trạng thái cần điều tra/recount. Không chọn count sao cho difference bằng0.

### 4.5. Kiểm tra khóa bằng hành vi thực

Ca thử posting block cần dùng tài khoản nghiệp vụ thực và một movement nằm trong phạm vi dự kiến bị chặn. Xác nhận lỗi xuất phát từ PI block, không phải thiếu quyền hoặc kỳ đóng.

Nếu hệ thống cho một kênh tích hợp post trong khi UI bị chặn, ghi phạm vi kiểm soát còn thiếu. Nếu thiết kế cho phép một loại movement riêng, phải ghi rõ ngoại lệ và cách đối chiếu, không tuyên bố “khóa toàn kho”.

Sau hoàn tất, kiểm tra việc gỡ block/trạng thái còn mở theo thiết kế. Không để một phiếu kiểm kê bỏ dở làm kho bị khóa không có chủ xử lý, cũng không tự xóa phiếu để mở kho khi chưa hoàn tất quyết định.

## 5. Vai trò, phê duyệt và tolerance

### 5.1. Phân công theo quyết định

| Vai trò | Trách nhiệm | Điểm cần tách theo thiết kế |
|---|---|---|
| Người lập kế hoạch | Chọn phạm vi, mốc và phương pháp | Không tự xác nhận mọi chênh do mình quản lý |
| Người đếm | Ghi nhận thực tế và stock key | Không sửa book để khớp số đếm |
| Người nhập count | Nhập đúng phiếu/thiết bị đã ký | Không tự đổi kết quả đếm chưa có căn cứ |
| Người đếm lại | Kiểm chứng item nghi ngờ | Nên độc lập với lần đếm đầu theo chính sách |
| Người phân tích | Kiểm tra cut-off, đơn vị, vị trí và chứng từ | Không đổi reason để né cấp duyệt |
| Người duyệt | Chấp nhận/reject phạm vi điều chỉnh | Không phê duyệt chung cho số chưa chốt |
| Người post difference | Hạch toán đúng item đã duyệt | Không vượt quyết định dù tolerance cho phép |
| Quản trị phân quyền/cấu hình | Duy trì quyền, tolerance, workflow | Không tự nâng hạn mức để vượt ca lỗi |
| Kế toán/kiểm soát | Đối chiếu tài khoản và kỳ | Không dùng bút toán G/L rời để thay điều chỉnh vật tư |

Một người có thể kiêm nhiều vai trong bài diễn tập, nhưng phải nêu điều đó và kiểm chứng quyền bằng các tài khoản phù hợp. Trong thiết kế có yêu cầu độc lập, không dùng cùng user để tạo, duyệt và post rồi coi như đã chứng minh phân tách nhiệm vụ.

### 5.2. Phê duyệt nghiệp vụ không phải tolerance kỹ thuật

Tolerance là giới hạn hệ thống áp cho user/group và chức năng nhất định. Nó có thể ngăn post khi giá trị chứng từ hoặc item vượt ngưỡng. Nó không tự giải thích:

- Ai đã xác minh count.
- Có cần recount hay điều tra không.
- Lý do shortage/excess có hợp lệ không.
- Người duyệt có quyền đối với plant/giá trị này không.
- Bản duyệt còn khớp với số count/giá trị hiện tại không.

SAP mô tả giới hạn giá trị theo user group cho physical inventory document và item, trong đó vượt ngưỡng có thể ngăn post cả chứng từ hoặc item tương ứng. Cần kiểm thử đúng ngưỡng thực tế, không lấy một giá trị mẫu trong Best Practice làm hạn mức mặc định của dự án. Xem [SAP Help — Posting Inventory Differences](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/5161bd534f22b44ce10000000a174cb4.html).

Nếu người có quyền post cao hơn thực hiện sau khi được duyệt, đó là phân công có kiểm soát. Không yêu cầu người ít quyền tạm đổi group hoặc chia chứng từ nhỏ để lách hạn mức.

### 5.3. Xác định cơ chế phê duyệt thật sự có trong hệ thống

Không mặc định mọi triển khai SAP đều có cùng nút Approve hoặc một flexible workflow chuẩn giống nhau cho physical inventory differences.

Nhóm Functional phải ghi rõ:

1. Có workflow/phê duyệt tích hợp nào đang dùng, đúng sản phẩm/release nào.
2. Điểm khóa kỹ thuật trước post là gì.
3. Quyền và tolerance áp cho người nhập/count/post.
4. Nếu duyệt bằng hệ thống ngoài hoặc ticket, cách liên kết với PI document/item và phiên bản số liệu.
5. Ai kiểm tra duyệt trước post và cơ chế nào ngăn bypass.
6. Trạng thái bị reject/đang recount có được chặn post không.
7. Thay count hoặc giá trị sau duyệt có buộc xem xét lại không.
8. Job/API/background user có tuân thủ cùng kiểm soát không.

Nếu thiết kế chỉ có phê duyệt qua hồ sơ ngoài và người post kiểm tra thủ công, phải nói đúng như vậy. Không viết “SAP tự chặn trước duyệt” nếu chưa có bằng chứng hành vi.

### 5.4. Nội dung tối thiểu của một quyết định duyệt

Hồ sơ cần chỉ ra:

- PI document, năm và từng item hoặc tập item cụ thể.
- Material, plant/storage location và các stock key.
- Book quantity và count cuối được chấp nhận.
- Difference quantity theo hướng tăng/giảm.
- Giá trị dự kiến và phương pháp tính/tiền tệ.
- Lý do, bằng chứng và kết quả recount.
- Giao dịch cut-off liên quan đã xử lý.
- Người đề nghị, kiểm tra, duyệt và post.
- Ngày giờ, phạm vi, thời hạn hoặc điều kiện hiệu lực.
- Item được duyệt, chưa duyệt hoặc bị từ chối.

Một chữ ký “đồng ý kiểm kê” trước khi có count chưa phải quyết định post tất cả chênh lệch về sau. Một approval cho count 94 không tự bao phủ count 96 đã thay đổi, dù mức shortage giảm. Cần giữ liên kết và quy tắc xem xét lại được thống nhất.

### 5.5. Không bù thừa/thiếu để né kiểm soát

Nếu một item thiếu400.000 và item khác thừa600.000, giá trị ròng+200.000 không thay thế hai item gốc. Có thể có chính sách duyệt dựa trên giá trị tuyệt đối từng item và tổng gross, trong khi báo cáo tài chính còn trình bày số ròng theo tài khoản.

Functional phải phân biệt:

- Tổng signed/net để đối chiếu biến động giá trị.
- Tổng tuyệt đối/gross để đánh giá mức độ sai lệch.
- Tỷ lệ và giá trị từng item.
- Cách hệ thống thực sự tính tolerance trong chức năng đang dùng.
- Chính sách phê duyệt riêng của tổ chức.

Không khẳng định một công thức gross/net là thuật toán SAP mặc định nếu chưa kiểm tra. Bộ số liệu của bài sẽ dùng gross cho chính sách duyệt giả định và ghi rõ đó là quy tắc đào tạo.

## 6. Bộ dữ liệu thực hành

### 6.1. Điều kiện ca chính

- Company code đào tạo C981.
- Plant/vùng định giá P981.
- Storage location S001.
- Vật tư sở hữu của công ty, unrestricted-use, không split/special stock.
- Base unit EA; không có quy đổi khác ở ca chính.
- Price control S, price unit1, giá chuẩn không đổi trong ca.
- Tiền tệ VND.
- Không thuế, chi phí mua, tỷ giá hoặc đánh giá lại cuối kỳ trong phép tính.
- Chốt mốc09:00 ngày20/06/2026, giờ Việt Nam.
- Không có giao dịch xen giữa count và post difference ở ca chính.
- Các nhãn PI-981 và REC-981 là tham chiếu bài; dùng số thật hệ thống cấp.

Dữ liệu mở đầu:

| Vật tư | Book quantity | Giá chuẩn/EA | Giá trị sổ trước | Kết quả đếm đầu |
|---|---:|---:|---:|---:|
| KIEM-A | 100 EA | 100.000 | 10.000.000 | 94 EA |
| KIEM-B | 50 EA | 200.000 | 10.000.000 | 53 EA |
| KIEM-C | 10 EA | 50.000 | 500.000 | 0 EA, đã đếm thật |
| Tổng giá trị | | | 20.500.000 | Chưa chốt để post |

Không cộng100+50+10 thành một chỉ tiêu lượng có ý nghĩa kinh doanh chung nếu đây là ba loại vật tư khác nhau. Tổng160 EA chỉ là tổng số học của ba dòng cùng đơn vị, không thay đối chiếu từng SKU.

### 6.2. Quyết định recount của ca

KIEM-A có count đầu94 và được yêu cầu đếm lại. Lần đếm lại độc lập xác nhận96 EA, vì lần đầu bỏ sót2 EA trong một vị trí thuộc phạm vi. KIEM-B và KIEM-C được kiểm tra nhận diện/đơn vị và chấp nhận53,0.

Kết quả cuối để trình duyệt:

| Vật tư | Book tại mốc | Count cuối | Chênh lượng | Giá chuẩn/EA | Chênh giá trị dự kiến |
|---|---:|---:|---:|---:|---:|
| KIEM-A | 100 | 96 | −4 | 100.000 | −400.000 |
| KIEM-B | 50 | 53 | +3 | 200.000 | +600.000 |
| KIEM-C | 10 | 0 | −10 | 50.000 | −500.000 |
| Tổng ròng giá trị | | | Không cộng khác SKU để quyết định | | −300.000 |
| Tổng tuyệt đối giá trị | | | | | 1.500.000 |

Không post shortage−6 của count 94 rồi thêm+2 để tạo kết quả96 nếu recount diễn ra trước post. Dùng kết quả cuối theo liên kết recount được hỗ trợ; giữ count 94 làm lịch sử, không coi cả hai cùng là kết quả post.

### 6.3. Chính sách duyệt giả định

Để tập kiểm soát, doanh nghiệp đào tạo đặt:

- Mọi difference khác0 phải được kiểm tra trước post.
- Người nhập count không tự duyệt điều chỉnh của mình.
- Một dòng có giá trị tuyệt đối trên300.000 cần cấp duyệt cao hơn.
- Một bộ hồ sơ có tổng tuyệt đối trên1.000.000 cần kiểm soát viên xem xét.
- Không chia hồ sơ để tránh ngưỡng.
- Chỉ post các item và phiên bản số liệu đã được duyệt.
- Hạn mức kỹ thuật của từng user phải được đọc và kiểm thử riêng.

Đây là chính sách minh họa, không phải cấu hình chuẩn SAP. Cả ba dòng cuối đều vượt300.000 theo quy tắc “trên”; tổng gross1.500.000 vượt1.000.000. Số net−300.000 không làm bộ này xuống dưới ngưỡng duyệt.

Nếu dự án thật dùng ≥ thay vì >, tiền tệ khác hoặc cách tính khác, phải ghi rõ và có ca đúng biên. Không dùng từ “khoảng300.000” cho một quy tắc cần kiểm thử.

### 6.4. Bảng kết quả sau điều chỉnh được duyệt

| Vật tư | Book trước | Difference post | Lượng sau | Giá trị sau theo S |
|---|---:|---:|---:|---:|
| KIEM-A | 100 | −4 | 96 | 9.600.000 |
| KIEM-B | 50 | +3 | 53 | 10.600.000 |
| KIEM-C | 10 | −10 | 0 | 0 |
| Tổng giá trị | 20.500.000 | −300.000 | Không dùng tổng EA thay từng SKU | 20.200.000 |

Bảng chỉ có tác động kiểm kê. Không cộng một hóa đơn, thanh toán hoặc nhánh freeze/GR20 vào đây. Nếu live stock khác mốc vì giao dịch hợp lệ, kết quả live cuối phải cộng biến động sau mốc theo nhật ký cut-off, thay vì bằng count cuối một cách máy móc.

## 7. Chuẩn bị kiểm kê và tạo chứng từ

### 7.1. Khảo sát môi trường

Ghi sản phẩm/release, client/tenant, hệ thống quản lý kho và ứng dụng thực tế. Trong một số môi trường có thể dùng các giao dịch PI cổ điển như MI01,MI04,MI07,MI11 theo quyền; triển khai khác dùng Fiori hoặc EWM.

Không coi tên transaction là bắt buộc cho mọi hệ thống. Xác nhận các chức năng tương đương:

- Tạo/hiển thị PI document.
- Nhập/sửa count.
- Tạo recount.
- Phân tích difference.
- Post difference và hiển thị follow-on docs.
- Kiểm soát block/freeze.
- Tolerance/authorization.
- Approval đang dùng.
- Report trạng thái và audit log.

Không dùng chức năng gộp nhập count và post difference trong ca có yêu cầu duyệt trước post nếu chức năng đó có thể bỏ qua bước kiểm soát. Phải thử đường shortcut hoặc API/job đang được triển khai, không chỉ đường UI chuẩn.

### 7.2. Chuẩn bị vùng đếm

- Sắp xếp và gắn nhãn các vật tư/vị trí dễ nhầm.
- Phân biệt own stock với hàng của bên khác.
- Chốt các phiếu nhận/xuất/chuyển đang mở và liệt kê ngoại lệ.
- Xác định vật tư nằm ở staging, khu quality, blocked, returns.
- Làm rõ cách đếm thùng lẻ, kiện đóng, trọng lượng hoặc số đo.
- Kiểm tra thiết bị cân/đo và tỷ lệ quy đổi đã được duyệt.
- Phân vùng để không đếm hai lần cùng một pallet.
- Có quy tắc đánh dấu vị trí đã đếm và xử lý người vận chuyển đi qua.
- Giao người chịu trách nhiệm cho hàng phát hiện ngoài danh sách.
- Chuẩn bị biểu mẫu/thiết bị không làm lộ book quantity cho người đếm nếu chính sách dùng blind count.

Blind count là một lựa chọn kiểm soát nghiệp vụ; không khẳng định mọi app mặc định ẩn số sổ. Phải kiểm tra bản in, màn hình, export và quyền xem nếu đó là yêu cầu của dự án.

### 7.3. Tạo PI document

Chọn đúng plant/storage location và stock type. Đọc lại danh sách item trước lưu:

1. Có đúng KIEM-A,B,C và stock key không.
2. Có dòng trùng hoặc phiếu PI khác đang bao phủ cùng tồn không.
3. Planned count date, document date và fiscal year phù hợp.
4. Posting block và freeze đặt theo thiết kế.
5. Reference nội bộ thể hiệnPI-981.
6. Phạm vi item và quy tắc tách chứng từ không làm mất liên kết duyệt.
7. Người đếm/người nhập được phân công.
8. Có chỗ lưu reason/attachment theo khả năng của ứng dụng.

Sau lưu, mở lại PI document và ghi số/năm thật. Không coi màn hình đang ở chế độ edit là bằng chứng dữ liệu đã được lưu.

### 7.4. Bằng chứng đường cơ sở

Lưu số sổ, giá và cấu hình phục vụ phép tính ở đúng mốc:

- Book quantity trong PI document.
- Live stock report tại mốc.
- Price control S, giá, price unit và currency.
- Trạng thái freeze/block.
- Danh sách movement quanh mốc.
- Phiếu đếm đã phát hành, mã phiên bản.
- Người và thời điểm thực hiện.

Nếu báo cáo current stock khác book của PI vì freeze hoặc cut-off, giải thích ngay. Không sửa một trong hai số để cho bằng nhau trước khi biết nguồn khác biệt.

## 8. Đếm thực tế và nhập kết quả

### 8.1. Người đếm ghi số thực tế

Ở từng vị trí và stock key:

1. Đọc nhãn material, batch/serial, stock type và đơn vị.
2. Kiểm tra các khu vực liên quan để không bỏ sót hoặc đếm trùng.
3. Đếm/cân/đo theo phương pháp được giao.
4. Ghi quantity và đơn vị đếm, thời điểm, người đếm.
5. Ghi các trường hợp không xác định được, nhãn hỏng hoặc hàng nằm ngoài danh sách.
6. Xác nhận khu vực đã đếm bằng cơ chế đang dùng.
7. Giữ bản đếm đầu khi cần recount, không thay bằng một con số không có lịch sử.

Nếu dùng thùng10 EA, ghi rõ số thùng nguyên và EA lẻ, cũng như hệ số quy đổi đã được xác nhận. Ví dụ9 thùng +6 EA =96 EA nếu1 thùng =10 EA. Không nhập9,6 thùng nếu ứng dụng/đơn vị không hỗ trợ hoặc gây làm tròn khác.

Không đoán số bằng cách đếm vài pallet rồi nhân khi hàng không đồng nhất hoặc phương pháp sampling chưa được duyệt. Không lấy book quantity làm số đếm cho vị trí chưa kiểm tra.

### 8.2. Nhập count đúng item

Người nhập chọn đúng PI document/năm và item. Đối chiếu với phiếu đếm trước khi lưu:

- KIEM-A 94 EA ở lần đầu.
- KIEM-B 53 EA.
- KIEM-C zero count đã xác nhận.
- Count date/time và đơn vị theo yêu cầu ứng dụng.
- Batch/serial đúng.
- Chưa có difference post cho các item này.

Sau lưu, mở lại dữ liệu để xác nhận “đã đếm” và số đã nhập. Kiểm tra trạng thái difference chưa post và live stock chưa bị điều chỉnh do bước nhập count thông thường của ca.

Nếu app có thao tác kết hợp count/post, chọn đường phù hợp kiểm soát duyệt. Không dùng một chức năng all-in-one chưa được chặn chỉ vì nhanh hơn.

### 8.3. Zero count phải thể hiện đã đếm

KIEM-C được đếm thực và không còn hàng. Cần ghi zero count bằng chỉ báo/chức năng của ứng dụng, phân biệt với chưa đếm.

Trong giao diện cổ điển được SAP mô tả, chỉ nhập0 ở ô quantity có thể được hiểu là chưa đếm; cần chọn ZC. Ứng dụng hiện đại có thể trình bày khác, nên kiểm tra trường “Is Counted/Zero Count” tương ứng và đọc lại trạng thái. Xem [SAP Help — Entering a Physical Inventory Count](https://help.sap.com/docs/PRODUCT_ID/91b21005dded4984bcccf4a69ae1300c/4261bd534f22b44ce10000000a174cb4.html).

Ca âm hữu ích là để trống một item chưa đếm và ghi0 có chủ ý ở item khác. Hai trạng thái phải được phân biệt trong danh sách và không cho post một item “chưa đếm” như đã xác nhận hết hàng.

Không xóa item KIEM-C khỏi PI document chỉ vì count 0. Nếu book 10 và thực0, item này có shortage10 cần được kiểm tra và duyệt, không phải một item không áp dụng.

### 8.4. Tính chênh lần đầu để quyết định theo dõi

| Item | Book | Count đầu | Chênh lượng | Chênh giá trị dự kiến |
|---|---:|---:|---:|---:|
| KIEM-A | 100 | 94 | −6 | −600.000 |
| KIEM-B | 50 | 53 | +3 | +600.000 |
| KIEM-C | 10 | 0 | −10 | −500.000 |
| Net giá trị | | | | −500.000 |
| Gross giá trị | | | | 1.700.000 |

Đây là số phân tích lần đầu, chưa phải bộ được duyệt để post. Không trình net−500.000 một mình mà giấu hai dòng KIEM-A/B bù nhau.

Tỷ lệ chênh lượng có thể dùng làm chỉ tiêu phân tích nếu book khác0: KIEM-A−6%, KIEM-B+6%, KIEM-C−100%. Với book 0, không chia cho0; trình lượng và giá trị tuyệt đối cùng quy tắc xử lý riêng.

### 8.5. Sai nhập liệu và lỗi đếm là hai trường hợp

**Sai nhập liệu:** phiếu đã ký96 nhưng người nhập gõ69. Cần sửa theo chức năng phù hợp trước difference post, giữ bằng chứng phiếu96 và lịch sử correction nếu có.

**Nghi ngờ đếm sai:** phiếu đếm đầu ghi94, cần người khác kiểm tra thực tế. Đây là recount, không chỉ đổi quantity thành96 theo lời nói.

**Sau difference đã post:** không dùng thao tác sửa count như thể chưa hạch toán. Chọn quy trình khắc phục được hỗ trợ, có phê duyệt và liên kết chứng từ. Phần này được tách ở mục xử lý sau post.

Một correction cần lý do rõ, người thực hiện và thời điểm. Không sửa số xuống dưới tolerance để tránh yêu cầu đếm lại hoặc cấp duyệt cao hơn.

### 8.6. Import count hoặc thiết bị RF

Nếu count được nhập từ file, scanner hoặc RF:

- Kiểm tra định danh PI document/year/item và stock key.
- Phân biệt blank,0 và zero count flag.
- Kiểm tra đơn vị, dấu thập phân và quy đổi.
- Không cho một dòng import áp vào nhiều item giống tên.
- Ghi mã lô nhập, log thành công/lỗi và danh sách chưa xử lý.
- Kiểm tra chống gửi lại tạo count hoặc post trùng.
- Đọc lại sample và tổng số item bằng chứng có thể kiểm tra.
- Dùng tài khoản kỹ thuật có quyền phù hợp, cùng yêu cầu duyệt trước post.

Nếu file chỉ gửi count, không kết luận nó đã hạch toán adjustment. Nếu tích hợp có quyền kết hợp count và post, phải đưa nó vào ca bypass phê duyệt.

## 9. Phân tích chênh lệch và recount

### 9.1. Trình tự tìm nguyên nhân trước khi điều chỉnh

Với từng item khác0:

1. Xác nhận đúng vật tư/stock key và phạm vi vị trí.
2. Kiểm tra đơn vị/hệ số và cách đo.
3. Kiểm tra số đếm ban đầu, chữ số đảo và nhập liệu.
4. Đối chiếu các vị trí khác, pallet lẻ và khu staging.
5. Kiểm tra movement/cut-off và chứng từ chờ.
6. Kiểm tra stock in transfer/in transit và hàng bên thứ ba.
7. Kiểm tra phiếu đếm khác có bao phủ trùng không.
8. Quyết định recount nếu dữ liệu chưa đủ chắc.
9. Phân loại nguyên nhân đã chứng minh hoặc còn mở.
10. Trình bộ số cuối và bằng chứng cho người duyệt.

Không ghi GR mua hàng giả cho3EA thừa ở KIEM-B nếu chưa xác định đây là một lần nhận mua ngoài chưa được ghi. Nếu phát hiện giao dịch nguồn thực bị thiếu, xử lý đúng chứng từ đó và đánh giá lại chênh kiểm kê trước post; không post cả receipt nguồn và excess PI cho cùng3EA.

### 9.2. Khởi tạo recount

KIEM-A được chọn recount vì count 94 cần kiểm chứng. Tạo recount bằng chức năng của hệ thống, chỉ chọn item cần đếm lại và ghi lý do.

SAP mô tả recount tạo một PI document mới cho các item được chọn; item tương ứng ở chứng từ gốc không còn được xử lý tiếp theo luồng cũ. Cần giữ liên kết original–recount để tránh post cả hai kết quả. Xem [SAP Help — Initiating a Recount](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/4e61bd534f22b44ce10000000a174cb4.html).

Trong bài:

- PI-981 gốc có KIEM-A 94, KIEM-B 53, KIEM-C 0.
- REC-981 là nhãn của PI recount do hệ thống cấp cho KIEM-A.
- Người đếm lại kiểm tra cùng phạm vi được xác lập, không cộng giao dịch sau mốc tùy ý.
- Count được chấp nhận cuối của KIEM-A là96.
- Không post shortage−6 từ original KIEM-A.
- KIEM-B và KIEM-C tiếp tục theo các item hợp lệ ở chứng từ gốc nếu thiết kế hỗ trợ.

Tên nhãn “REC-981” không có nghĩa SAP có riêng một loại số như vậy. Lưu số/năm chứng từ mới và quan hệ thật.

### 9.3. Đếm lại phải có phạm vi và mốc

Nếu recount diễn ra sau khi kho đã mở và hàng tiếp tục chạy, không đơn giản đếm current stock rồi so với book snapshot cũ. Cần quản lý mốc recount/cut-off theo chức năng và quy trình hiện hữu.

Ca chính giả định không có movement xen giữa nên96 có thể so trực tiếp với book 100. Trong môi trường hoạt động liên tục, người phân tích phải giải thích cách các giao dịch giữa lần đầu và lần lại được xử lý. Nếu chưa có cơ sở, giữ trạng thái chưa chấp nhận để post.

Một recount phải độc lập về thao tác đếm theo chính sách, không chỉ một người bấm “recount” rồi chép lại số94. Ngược lại, không đổi96 thành100 để report không còn shortage.

### 9.4. Bảo toàn bản đầu và bản cuối

Hồ sơ nên có:

| Nội dung | Giá trị bài |
|---|---|
| Count đầu KIEM-A | 94 EA |
| Difference đầu | −6 EA/−600.000 |
| Lý do recount | Nghi ngờ bỏ sót vị trí |
| Người/time recount | Điền thực khi chạy |
| Count lại | 96 EA |
| Bằng chứng khác biệt | 2 EA nằm trong một vị trí thuộc phạm vi bị bỏ sót |
| Difference cuối | −4 EA/−400.000 |
| Document active dùng post | PI recount thật, không item gốc đã được thay |
| Quyết định | Duyệt/giữ/reject theo hồ sơ |

Giữ lịch sử94 không có nghĩa tính nó như một shortage đã xảy ra rồi bị bù+2. Chỉ post−4 theo bộ được chấp nhận trước hạch toán.

### 9.5. Khi nào không cần post difference?

Nếu book và count cuối khớp, không có lượng chênh cần điều chỉnh. Vẫn cần hoàn tất trạng thái kiểm kê theo quy trình và lưu bằng chứng count, không bỏ item như chưa được kiểm kê.

Nếu chênh do chứng từ nguồn chưa ghi đã được xử lý hợp lệ, cần tính lại trên đúng cơ sở và kiểm tra count/book/time. Không post một adjustment để “bảo đảm chắc chắn” khi nguồn đã sửa đủ.

Nếu item bị loại vì phạm vi sai, phải có quyết định và trạng thái thích hợp; không xóa nó chỉ để giảm số dòng lệch trong KPI.

## 10. Trình và phê duyệt bộ số cuối

### 10.1. Hồ sơ trình duyệt của ca chính

Bộ cuối gồm:

- KIEM-A−4EA/−400.000 từ recount 96 so book 100.
- KIEM-B+3EA/+600.000 từ count 53 so book 50.
- KIEM-C−10EA/−500.000, zero count đã xác nhận.
- Net giá trị−300.000.
- Gross1.500.000.
- Không có movement hoặc thay giá xen giữa.
- Reason/bằng chứng theo từng item.
- Document/item active và item gốc không được post.
- Phê duyệt theo cấp cao hơn vì các ngưỡng giả định.

Không dùng tổng1.500.000 làm một movement quantity hoặc value nhập rời. Các material có giá khác nhau, nên post đúng từng difference để hệ thống ghi lượng và giá trị theo dữ liệu định giá.

### 10.2. Mẫu nội dung quyết định

> Chấp nhận bộ kết quả kiểm kê tạiP981/S001, mốc09:00 ngày20/06/2026, theo danh sách PI document/item và recount đính kèm. Cho phép điều chỉnh KIEM-A giảm 4EA, KIEM-B tăng3EA, KIEM-C giảm10EA. Giá trị dự kiến theo giá chuẩn hiện hành và giả định không đổi giá lần lượt−400.000,+600.000,−500.000VND; net−300.000,gross1.500.000. Không bao gồm item hoặc phiên bản count khác. Người post cần đối chiếu trạng thái active, kỳ và giá trị thực trước lưu; nếu khác bộ được duyệt phải đưa lại người có thẩm quyền xem xét.

Mẫu chỉ là nội dung nghiệp vụ đào tạo. Cần bổ sung người duyệt, timestamp, số thực và liên kết bằng chứng. Không tuyên bố có workflow với đúng form này trong mọi SAP.

### 10.3. Duyệt một phần

Nếu chỉ KIEM-A và KIEM-B được duyệt, KIEM-C chờ xác minh, người post phải chọn đúng hai item được phép theo chức năng. Không mass post cả document vì header có một dấu “approved”.

Nếu hệ thống/tolerance không cho post một phần, hoặc số vượt document tolerance ngăn mọi difference, cần xử lý theo thiết kế phân quyền/phê duyệt đã được thống nhất. Không tách item ra thành hồ sơ mới chỉ để né mức giới hạn.

Trạng thái của KIEM-C phải có owner và thời hạn, để không bị xem là đã xử lý. Bộ kết quả phải nói số nào đã hạch toán và số nào còn ở trạng thái chờ.

### 10.4. Thay đổi sau duyệt

Nếu count, reason, stock key hoặc giá trị dự kiến thay đáng kể sau duyệt:

1. Giữ phiên bản phê duyệt cũ.
2. Ghi thay đổi và nguyên nhân.
3. Tính lại lượng/giá trị/net/gross.
4. Đánh giá cấp duyệt theo quy tắc.
5. Chỉ post khi quyền và bằng chứng hiện hành đáp ứng.
6. Kiểm thử cách ngăn post bằng approval cũ, kể cả mass action/API/job.

Không coi việc shortage giảm từ−6 thành−4 là đủ để tự dùng lại quyết định đã duyệt trước đó nếu policy yêu cầu duyệt đúng count cuối. Trong ca chính, lần duyệt diễn ra sau recount để tránh vấn đề này.

## 11. Post chênh lệch và đọc tác động MM–FI

### 11.1. Điều kiện trước khi post

Người có quyền hạch toán phải kiểm tra ngay trước thao tác:

1. Có quyết định hợp lệ cho đúng item và count cuối.
2. Item KIEM-A đang dùng recount, không item gốc đã chuyển xử lý.
3. KIEM-B 53 và KIEM-C zero count đã được xác nhận.
4. Difference quantity đúng−4,+3,−10.
5. Giá/price unit/currency vẫn đúng giả định.
6. Không có movement làm thay đổi cách đối chiếu mốc.
7. Count date, posting date, fiscal year và kỳ phù hợp.
8. Reason code/ghi chú có cơ sở và đúng quy định.
9. User thực thi nằm trong quyền/tolerance được cấp.
10. Chưa có material document adjustment cho cùng kết quả.
11. Nếu mass posting, tập item không chứa dòng chưa duyệt.
12. Nếu tích hợp EWM, không có điều chỉnh tương ứng đã gửi về.

Một thông báo giá trị/tolerance khác bộ dự kiến là điểm cần kiểm tra. Không đổi posting date hoặc dùng user quyền cao hơn để “cho qua” trước khi giải thích nguyên nhân.

### 11.2. Lưu đúng loại nghiệp vụ kiểm kê

Thực hiện Post Inventory Differences qua chức năng đúng của ứng dụng. Không dùng receipt501, initial stock561 hoặc scrap551 thay cho PI difference chỉ vì chúng cũng làm tăng/giảm tồn. Các giao dịch đó có mục đích và dấu vết khác.

Đối với unrestricted own stock trong quy trình thông thường, movement của chênh kiểm kê thường gặp là701 cho tăng và702 cho giảm; hệ thống xác định theo hướng difference và stock type/quy trình. Không áp701/702 cho mọi quality, blocked, special stock hoặc EWM scenario, và không nhập tay một movement khác để bỏ PI approval.

Sau post:

- Ghi số material document/năm.
- Ghi accounting document hoặc journal entry liên quan nếu có.
- Đọc trạng thái Difference Posted trên từng item.
- Kiểm tra người post, timestamp và posting date.
- Kiểm tra link original/recount/follow-on docs.
- Đối chiếu số lượng đã điều chỉnh.
- Đọc tồn sau và giá trị.
- Kiểm tra block và các item còn mở theo thiết kế.

Không kết luận đã xong chỉ vì UI báo thành công. Cần tra chứng từ đã lưu và tác động số dư.

### 11.3. Ca chính: số lượng sau post

Do không có movement xen giữa, live stock trước adjustment bằng book tại mốc.

| Vật tư | Trước post | Difference hợp lệ | Sau post |
|---|---:|---:|---:|
| KIEM-A | 100 EA | −4 EA | 96 EA |
| KIEM-B | 50 EA | +3 EA | 53 EA |
| KIEM-C | 10 EA | −10 EA | 0 EA |

Sau post, KIEM-A không phải94 và cũng không phải98. Nếu post shortage−6 ở document gốc rồi thêm−4 từ recount, hệ thống sẽ giảm trùng; đó là một lỗi nghiêm trọng cần phát hiện từ document flow.

Với KIEM-C,0 sau post là kết quả đúng của shortage10 đã được duyệt. Trạng thái “zero count” trước post và “live stock0” sau post cần được phân biệt.

### 11.4. Giá trị theo giá chuẩn của ví dụ

Giá chuẩn/price unit của ca không thay:

- KIEM-A:4 ×100.000 =400.000 giảm tồn.
- KIEM-B:3 ×200.000 =600.000 tăng tồn.
- KIEM-C:10 ×50.000 =500.000 giảm tồn.

Bút toán giải thích ở mức vai trò tài khoản:

| Item | Nợ | Có |
|---|---|---|
| KIEM-A thiếu4 | Chi phí/chênh lệch thiếu kiểm kê400.000 | Tồn kho KIEM-A 400.000 |
| KIEM-B thừa3 | Tồn kho KIEM-B 600.000 | Thu nhập/đối ứng thừa kiểm kê600.000 |
| KIEM-C thiếu10 | Chi phí/chênh lệch thiếu kiểm kê500.000 | Tồn kho KIEM-C 500.000 |

Tổng bên Nợ và Có của tập biến động đều1.500.000 trong mô hình trình bày này. Tồn ròng giảm300.000; chi phí thiếu tổng900.000 và đối ứng thừa600.000. Tài khoản thật có thể được doanh nghiệp tổ chức khác nhau, nhưng phải giải thích được từng dòng và tổng đối ứng.

SAP mô tả difference được ghi như inward/outward movement vào tài khoản tồn và đối ứng chênh lệch; với non-valuated stock có thể không cần accounting document. Xem [SAP Help — Physical Inventory: Differences](https://help.sap.com/docs/SAP_ERP/75c4b203fca64320b998cc04e2eb1468/fa9bc7536e8e2a4be10000000a174cb4.html).

Các nhãn “chi phí” và “thu nhập” ở bảng dùng để đọc cơ chế, không phải hướng dẫn áp một số tài khoản theo chuẩn kế toán quốc gia. Cần phê duyệt mapping và các chiều kế toán thực của tổ chức.

### 11.5. Không nhầm điều chỉnh lượng với đổi giá

Một shortage4EA làm lượng giảm và giá trị tồn giảm theo cơ sở định giá. Nó không phải quyết định đổi Standard Price từ100.000 sang một giá khác.

Nếu stock dùng V hoặc có Material Ledger/Actual Costing, cần đọc phương pháp và giá trị do hệ thống xác định theo môi trường. Giá trị tại màn hình phân tích trước post có thể là dự kiến; khi post, phải lưu giá trị thật và giải thích chênh với hồ sơ duyệt nếu có.

Không thay price control hoặc nhập giá mới để làm difference value xuống dưới hạn mức. Nếu giá master sai thật, xử lý theo quy trình quản trị giá riêng rồi đánh giá lại ảnh hưởng kiểm kê; không dùng PI để che lỗi định giá.

### 11.6. Đối chiếu số dư cuối

| Chỉ tiêu | Trước | Biến động PI | Sau |
|---|---:|---:|---:|
| Giá trị KIEM-A | 10.000.000 | −400.000 | 9.600.000 |
| Giá trị KIEM-B | 10.000.000 | +600.000 | 10.600.000 |
| Giá trị KIEM-C | 500.000 | −500.000 | 0 |
| Tổng giá trị phạm vi | 20.500.000 | −300.000 | 20.200.000 |

Kiểm tra cả từng SKU và tổng. Tổng ròng đúng có thể che hai item sai bù nhau. Ví dụ giảm600.000 KIEM-A và tăng800.000 KIEM-B thay vì−400.000/+600.000 vẫn có net+200.000 ở hai dòng nhưng sai từng lượng/giá trị.

Nếu tài khoản tồn chứa nhiều material ngoài bộ này, không đòi tổng G/L toàn tài khoản phải bằng20.200.000. Chọn đúng company code, ledger, currency, kỳ và scope để đối chiếu phần biến động kiểm kê.

### 11.7. Khi count khác book nhưng không có FI

Trước khi kết luận thiếu chứng từ kế toán, kiểm tra stock có được định giá không, quantity difference thực có khác0 không và thao tác đã thật sự post difference hay mới nhập count.

Non-valuated stock có thể có điều chỉnh lượng mà không tạo FI theo luồng tương ứng. Special stock và chủ sở hữu phải được xác định đúng. Không thêm một bút toán G/L thủ công chỉ vì kỳ vọng “mọi PI đều cóFI”.

Ngược lại, nếu stock được định giá và difference đã post mà không tìm được FI liên quan, cần truy document flow/log, không bỏ qua bằng cách ghi một journal entry riêng làm cho tổng khớp.

## 12. Kỳ, ngày hạch toán và lỗi sau post

### 12.1. Count date và posting date phải có ý nghĩa

Count date thể hiện mốc kiểm kê theo quy trình; posting date quyết định kỳ hạch toán. Planned count date và fiscal year của PI document cũng liên quan điều kiện xử lý tiếp.

Tài liệu SAP nêu giới hạn về kỳ và năm của post difference, gồm trường hợp được phép hạch toán kỳ trước. Không tự đổi ngày sang tháng khác để vượt lỗi kỳ đóng. Cần để chủ kế toán quyết định cách xử lý theo quy trình và hỗ trợ của hệ thống. Xem [SAP Help — Posting Inventory Differences](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/5161bd534f22b44ce10000000a174cb4.html).

Ca kiểm thử cần kiểm tra ngày/năm ở biên nếu dự án có xử lý qua tháng/năm. Một ca ngày20/06 trong kỳ mở không chứng minh luồng31/12→01/01 hoạt động đúng.

### 12.2. Timeout khi post difference

Khi UI không trả kết quả rõ:

1. Dừng thao tác post lại.
2. Mở PI document/item từ phiên đọc khác hoặc chức năng tra cứu phù hợp.
3. Kiểm tra Difference Posted và follow-on material document.
4. Tra accounting document và biến động tồn.
5. Xem log/job/import nếu luồng nền.
6. Xác nhận giao dịch đã commit hay chưa.
7. Chỉ chạy phần thực sự chưa hoàn thành.

Nếu đã có adjustment−4 cho KIEM-A, không tạoPI mới count 96 rồi post thêm−4 theo giả định book 100 cũ. Tồn hiện tại đã thay đổi; một lần ghi lặp không thể được hợp thức hóa bởi bản duyệt cũ.

### 12.3. Phát hiện count sai sau difference đã post

Không coi mọi chứng từ PI có thể đảo như mộtGR mua hàng thông thường. Cách khắc phục phụ thuộc sản phẩm/release và loại chứng từ.

Ví dụ, SAP KBA3140804 về Public Edition nêu trường hợp material document từ PI với701/702 không được reverse qua chức năng thông thường; hướng xử lý chuẩn trong phạm vi KBA là tạoPI mới và nhập/post count đúng để sửa lượng. Cần kiểm tra sự áp dụng của KBA cho release thực tế, giữ liên kết với sai sót và phê duyệt lại. Xem [SAP KBA3140804 — Error M7130 when reversing a Material Document](https://userapps.support.sap.com/sap/support/knowledge/en/3140804).

Không dùng cùng một thao tác reversal cho mọi ECC/S4/EWM scenario dựa trên ví dụ này. Tìm hướng được hỗ trợ, ghi cả chứng từ cũ và chứng từ sửa, và đối chiếu tác động ròng.

### 12.4. Ví dụ correction sau post, tách nhánh

Giả sử một ca khác đã sai khi post KIEM-A từ100 về94, rồi mới xác minh thực đúng96. Không quay lại coi như chưa có lần giảm6.

Cần:

- Giữ chứng từ đã giảm6EA.
- Xác định live stock và các movement sau đó.
- Tạo hồ sơ sửa theo chức năng hỗ trợ.
- Nếu không có movement khác và live94, count đúng96 ở mốc sửa tạo excess2EA, không thêm shortage4EA.
- Trình duyệt quyết định correction, liên kết vớiPI gốc.
- Đối chiếu tổng tác động−6+2 =−4EA, giá trị ròng−400.000 trong giả định giá không đổi.

Đây không phải cách chạy ca chính. Ca chính thực hiện recount trước post nên chỉ ghi−4 một lần. Việc tách hai tình huống giúp tránh ghi cả correction sau post vào bảng của ca chưa post.

### 12.5. Không xóa lịch sử để mở kho

NếuPI bị bỏ dở, cần chủ quy trình quyết định hoàn tất, hủy/đánh dấu theo chức năng hoặc xử lý lại phạm vi. Không xóa chứng từ có ý nghĩa kiểm soát để che kết quả count hoặc bypass phê duyệt.

Một chức năng deletion có thể không đảo tác động đã hạch toán và có thể có giới hạn không thể hoàn tác. Trước khi dùng, đọc đúng tài liệu ứng dụng và đánh giá tác động đến block, item active và bằng chứng. Không xem “không còn thấy trong danh sách” là đã sửa tồn.

## 13. Nếu hệ thống dùng EWM

### 13.1. Phạm vi đếm theo bin/product/HU

EWM có thể kiểm kê theo storage bin hoặc product ở nhiều bin/HU. PI trong EWM cần đối chiếu đúng stock key, các warehouse task đang mở và trạng thái hàng. Không áp nguyên quy trình MI01/MI04 cho mọi vùng EWM-managed.

Theo SAP, physical inventory của EWM có những lựa chọn theo bin hoặc product, và posting differences cần tích hợp với ERP. Xem [SAP Help — Physical Inventory trong EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/4cb4e7d54c1f1921e10000000a15822b.html).

Functional phải biết bước nào cập nhật tồn EWM, bước nào đưa chênh lệch về MM/FI và trạng thái nào thể hiện quá trình đã hoàn tất ở cả hai đầu.

### 13.2. Difference Analyzer và giới hạn người dùng

Difference Analyzer hỗ trợ phân tích difference chi tiết hoặc lũy kế, khóa để điều tra, ghi chú và post về ERP trong mô hình tương ứng. Tolerance và quyền của người thực hiện ảnh hưởng khả năng post. Đừng coi đèn xanh là một quyết định duyệt kinh doanh nếu tổ chức yêu cầu bước riêng. Xem [SAP Help — Difference Analysis](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/4cb4e7d24c1f1921e10000000a15822b.html).

Phải đọc khác biệt giữa:

- Item difference và cumulative stock key.
- Chênh trong EWM đã được xác nhận và difference đã gửi ERP.
- Tolerance của bướcPI và của Difference Analyzer.
- User trực tiếp và background job user.
- Note/reason và approval có thẩm quyền.

### 13.3. Không điều chỉnh hai lần

NếuEWM đã tạo một difference được post vềERP, không tiếp tục tạoPI adjustment ởMM cho cùng shortage. Kiểm tra:

1. EWM document/item và count/recount.
2. Difference record và trạng thái post.
3. Message/interface log.
4. ERP material document nhận được.
5. FI document.
6. Tồn EWM và MM sau đồng bộ.
7. Có retry gửi trùng hoặc người dùng post bổ sung không.

Một queue truyền thành công chưa đủ chứng minh giá trị và tồn ởERP đã đúng. Một reportEWM đã khớp cũng chưa đủ chứng minhFI đã cập nhật. Bộ bằng chứng cần nối được hai đầu.

### 13.4. Khi task kho đang chạy

Chốt cách xử lý task picking/putaway trước khi count. Hàng có thể đang ở staging hoặc đã được task chuyển nhưng backend chưa hoàn thành bước khác. Không đếm hai lần ở bin nguồn và bin đích.

Nếu phải đếm khi kho vẫn vận hành, dùng cơ chế và quy trình đã được thiết kế choEWM, ghi mốc và trạng thái của từng task liên quan. Không gắn freeze book củaMM như một bảo đảm chung cho mọi hoạt động vật lý và mọi queueEWM.

## 14. Theo dõi sau điều chỉnh

### 14.1. Hoàn tất hồ sơ

Bộ đóng kiểm kê cần có:

- Phạm vi và mốc được duyệt.
- PI gốc và recount.
- Phiếu count/zero count và người thực hiện.
- Phân tích cut-off, đơn vị, vị trí và chứng từ.
- Difference cuối, reason và approval.
- Material/FI documents đã post.
- Tồn và giá trị trước/sau.
- Tolerance/authorization test liên quan.
- Item còn mở, owner và hạn xử lý.
- Bằng chứng block/giao dịch trở lại trạng thái vận hành phù hợp.

“Đã post” không tự đóng mọi nguyên nhân. Nếu thiếu do lỗi quy trình picking lặp lại, cần hành động khắc phục và theo dõi sau đó.

### 14.2. Chỉ tiêu phân tích phù hợp

Có thể theo dõi:

- Số item chưa đếm, đang recount, chờ duyệt, đã post.
- Giá trị shortage, excess, net và gross.
- Tỷ lệ item khớp0 difference.
- Số lần/count correction và post correction.
- Tuổi các item chờ xử lý.
- Mức chênh theo material, khu vực, reason và nhóm quản lý.
- Phần chênh phát hiện do cut-off hoặc đơn vị thay vì mất hàng.
- Tần suất tái diễn cùng nguyên nhân.

Không dùng net nhỏ làm chỉ tiêu duy nhất. Với ca chính, net giảm300.000 nhưng gross1.500.000 và cả ba item đều khác sổ. Chỉ báo accuracy cần quy ước rõ mẫu số và phạm vi; không nói “độ chính xác98%” khi chưa nêu tính theo lượng, item hay giá trị.

### 14.3. Kết luận có giới hạn rõ

Một kết luận phù hợp:

> Phạm viPI-981 tạiP981/S001 được chấp nhận sau recount KIEM-A. Các adjustment−4,+3,−10EA đã được post theo item active, giá trị lần lượt−400.000,+600.000,−500.000VND; tổng ròng−300.000 và gross1.500.000. Tồn cuối của ba material là96,53,0EA, tổng giá trị phạm vi20.200.000. Chứng từ và phê duyệt được liên kết trong hồ sơ. Các điều tra nguyên nhân còn mở: [ghi rõ].

Đây là mẫu sau khi có bằng chứng thực. Không chép số liệu kỳ vọng thành kết quả đã chạy. Nếu chỉ hoàn thành count mà chưa post, phải nói rõ tồn/live vàFI chưa được điều chỉnh bởiPI.

## 15. Ma trận kiểm thử

Các kết quả dưới đây là kỳ vọng của kịch bản, không phải biên bản đã thực thi. Chọn ca phù hợp triển khai và ghi lý do với các ca không áp dụng.

| Mã | Mục tiêu | Đầu vào/hành động | Kết quả cần chứng minh |
|---|---|---|---|
| PI-01 | Đúng phạm vi | Đọc P981/S001 và stock key | Không nhầm plant, kho, stock type, batch/owner |
| PI-02 | Tạo chứng từ | Tạo PI-981 với ngày/mốc đúng | Số/năm thật, item đúng và không trùng |
| PI-03 | Freeze book | Ca 100/90 rồi GR 20 | PI book giữ 100, chênh −10; không −30 |
| PI-04 | Posting block | Thử movement thuộc phạm vi khóa | Chặn vì PI theo yêu cầu, không phải lỗi khác |
| PI-05 | Phạm vi block | Ca ngoài vùng/stock type có kiểm soát | Không tuyên bố khóa rộng hơn tác động thật |
| PI-06 | Count lần đầu | A 94, B 53, C zero | Lưu đúng quantity, UoM, count status; chưa adjustment |
| PI-07 | Zero và chưa đếm | Một item zero, một item blank | Hai trạng thái khác nhau; không post blank như zero |
| PI-08 | Đơn vị đếm | 9 thùng + 6 EA, 1 thùng = 10 EA | Count 96 EA, quy đổi đúng |
| PI-09 | Correction nhập liệu | Phiếu 96 nhưng nhập 69 trước post | Sửa có lý do; không gọi là recount giả |
| PI-10 | Recount | Tạo recount A từ 94, nhập 96 | PI mới có liên kết; item gốc không dùng post |
| PI-11 | Tính cuối | A −4, B +3, C −10 | Net −300.000, gross 1.500.000 |
| PI-12 | Chưa duyệt | Người post thử trước quyết định | Bị ngăn theo thiết kế hoặc lỗ hổng được ghi rõ |
| PI-13 | Duyệt đúng bộ | Approval trỏ đúng docs/items/count | Không bao phủ sai phiên bản hoặc item chưa duyệt |
| PI-14 | Thay sau duyệt | Đổi count/reason/stock key trong ca được phép | Xem xét lại theo policy; không dùng approval cũ |
| PI-15 | Tolerance item | Dưới/đúng/trên ngưỡng của user | Kết quả đúng cấu hình tại item |
| PI-16 | Tolerance document | Nhiều item trong cùng chứng từ | Đúng ngưỡng document và phạm vi post |
| PI-17 | Chống chia để né duyệt | Các PI liên quan cùng đợt | Policy vẫn xét đúng hồ sơ |
| PI-18 | Mass post | Tập có item chờ hoặc reject | Không post ngoài phạm vi đã duyệt |
| PI-19 | API/job/import | Kênh thực đang triển khai | Cùng kiểm soát quyền, phiên bản và chống trùng |
| PI-20 | Post cuối | A −4, B +3, C −10 đã duyệt | Material/FI docs và item status đúng |
| PI-21 | Số dư cuối | Đọc từng SKU và tổng scope | 96, 53, 0 EA; giá trị 20.200.000 |
| PI-22 | Kỳ đóng | Ca được phép qua tháng/năm | Không tự đổi ngày để né điều kiện |
| PI-23 | Timeout | Phản hồi không rõ sau post | Tra backend trước thử lại; không duplicate |
| PI-24 | Sai sau post | Ca riêng 100→94 sai, đúng 96 | Quy trình sửa được hỗ trợ, liên kết cũ/mới |
| PI-25 | Non-valuated | Ca riêng đúng stock | Không kết luận thiếu FI chỉ vì không có journal |
| PI-26 | EWM | Difference gửi ERP | Không post đôi; warehouse/MM/FI khớp |
| PI-27 | Đóng đợt | Trạng thái/block/item mở | Không còn dòng vô chủ |
| PI-28 | Lịch sử | Count, approval và documents | Truy được kết quả đầu/cuối và người thực hiện |

### 15.1. Ca tolerance đúng biên

Ghi ngưỡng thật, tiền tệ, cách áp, user/group và app trước khi chạy. Chọn ba mức phù hợp dữ liệu sandbox: thấp hơn ngưỡng, đúng ngưỡng và cao hơn ngưỡng một đơn vị giá trị phù hợp currency.

Kết quả đúng bằng ngưỡng phải dựa trên quy tắc cấu hình/hành vi đã xác nhận. Không dùng cách diễn đạt “gần ngưỡng” rồi kết luận.

Thử một item vượt và một item trong ngưỡng để xem tác động đúng scope. Nếu document tolerance bị vượt, kiểm tra hành vi trên toàn document. Ghi kết quả thực, không suy ra chỉ từ một dòng cấu hình.

Không thay user group trong ca để lấy PASS. Nếu cần người có thẩm quyền cao hơn, dùng danh tính hợp lệ và quyết định đúng theo thiết kế, giữ dấu vết.

### 15.2. Ca chống bypass phê duyệt

Tùy triển khai, kiểm tra:

1. Người nhập count có thể post difference ngay không.
2. App/transaction khác có cho cùng user post không.
3. Mass action có bỏ qua trạng thái approval không.
4. Job nền có post item chưa duyệt không.
5. Import có kết hợp count và post không.
6. Count sửa sau approval có bị phát hiện không.
7. Approval header có cho item chưa duyệt đi qua không.
8. Quyền xóa/đánh dấu item có bị dùng để bỏ chênh lớn không.
9. Có thể chia PI của cùng đợt để né policy không.
10. Phần chưa tự chặn có được kiểm tra và giám sát theo thiết kế không.

Mục tiêu là chứng minh kiểm soát được thiết kế, không thao tác ngoài quyền. Nếu một đường được cấp hợp lệ vẫn bypass yêu cầu, ghi FAIL và nêu phạm vi. Policy bằng văn bản không phải bằng chứng kỹ thuật đã chặn.

### 15.3. Mẫu bản ghi một ca

| Trường | Nội dung cần ghi |
|---|---|
| Mã ca | PI-10 |
| Mục tiêu | Recount KIEM-A trước difference post |
| Environment | Product/release/client/tenant |
| Người/role | Người đếm đầu, đếm lại, nhập, duyệt, post |
| Scope | Material/plant/SLoc/stock type/batch/owner |
| PI nguồn | Số/năm/item thật, count 94, book 100 |
| Hành động | Initiate recount, count 96 |
| Kết quả document | Số recount mới, liên kết nguồn |
| Kết quả item gốc | Trạng thái không còn dùng post |
| Difference cuối | −4 EA, dự kiến −400.000 |
| Approval | Mã quyết định và phiên bản số liệu |
| Chứng từ post | Điền sau khi đủ điều kiện |
| Bằng chứng | Screenshot/report/log/số chứng từ |
| Kết luận | PASS/FAIL/BLOCKED, việc còn lại và owner |

### 15.4. Phân biệt FAIL với BLOCKED

| Tình huống | Kết luận phù hợp |
|---|---|
| Thiếu stock mở đầu hoặc quyền tạo PI | BLOCKED, nêu điều kiện thiếu |
| Lưu count 94 nhưng readback thành 49 | FAIL nếu đầu vào đã được xác nhận |
| Item chưa duyệt post được trái thiết kế | FAIL, lưu chứng từ phát sinh |
| Thiếu quyền xem FI | BLOCKED phần đối chiếu FI, chưa kết luận toàn ca PASS |
| API không được triển khai | Không áp dụng, nêu phạm vi |
| App không có Approve vì thiết kế dùng hồ sơ ngoài | Đánh giá cơ chế thật, không tự coi là lỗi |
| Count 0 bị hiểu chưa đếm | Kiểm tra cách nhập zero và hành vi đúng app |
| Item gốc vẫn post được sau recount trái luồng | FAIL, có nguy cơ điều chỉnh trùng |
| Net đúng nhưng từng item sai | FAIL đối chiếu chi tiết |

Đừng chạy tiếp để làm số cuối “đẹp” sau một lần post sai. Dừng bước phụ thuộc, bảo toàn chứng từ và chọn quy trình phục hồi được hỗ trợ.

## 16. Chẩn đoán sai lệch thường gặp

| Hiện tượng | Kiểm tra đầu tiên | Hướng phân tích |
|---|---|---|
| Chênh lớn bất thường | Ô count hay difference, UoM | Phiếu gốc, quy đổi và chữ số đảo |
| Count 0 nhưng vẫn Not Counted | Zero count flag | Phân biệt zero với blank |
| PI book khác current stock | Freeze, mốc, movements | Cut-off và cơ sở tính PI |
| GR sau đếm làm shortage tăng | Book determination | Không so count cũ với live book mới tùy ý |
| Recount có hai khả năng post | Original/recount status | Link docs và ca chống double post |
| Net nhỏ nhưng nhiều item lệch | Gross và từng stock key | Không bù thừa/thiếu để né duyệt |
| Không post được vì tolerance | User/group, item/document, currency | Đọc ngưỡng thật, không nâng quyền tạm |
| Approval nhưng count đã đổi | Phiên bản và scope | Chặn thay sau duyệt hoặc duyệt lại |
| Post được không cần approval | App khác/job/API/quyền trực tiếp | Ghi lỗ hổng kiểm soát |
| Count lưu nhưng tồn chưa đổi | Count hay difference đã post | Status và follow-on docs |
| Tồn đổi, chưa thấy FI | Valuated/non-valuated, ledger | Document flow, không thêm G/L rời |
| G/L tổng không bằng scope PI | Material khác, currency/kỳ | So đúng phạm vi biến động |
| Timeout | Có commit không | Readback backend, tránh trùng |
| Không reverse được PI material doc | Release và hạn chế PI | Quy trình correction hỗ trợ |
| EWM khớp, MM chưa khớp | Difference/queue/interface | Truy EWM→ERP material→FI |
| EWM đã gửi, MM lại giảm thêm | Điều chỉnh đôi | Liên kết stock key và chứng từ |
| Kho hết block nhưng chưa duyệt | Block được tháo khi nào | Không dùng block thay approval |
| Item biến mất khỏi report | Filter/deletion/recount | Truy lịch sử, không suy ra đã post |
| Value khác bản duyệt | S/V, price unit, giá/kỳ | Đọc giá trị thật, trình lại khi cần |
| Hàng ở bin đích, sổ còn nguồn | Warehouse task/cut-off | Không đếm hai đầu cùng pallet |

Các nhãn này là điểm bắt đầu điều tra. Mỗi nguyên nhân phải được chứng minh bằng dữ liệu/chứng từ.

### 16.1. Thứ tự xử lý một item lệch

1. Chốt stock key và PI document/item.
2. Chốt mốc book/count/post.
3. Đọc phiếu và trạng thái zero/recount.
4. Kiểm tra đơn vị và số nhập.
5. Tái dựng movement/cut-off.
6. Xác định count cuối được chấp nhận.
7. Đọc approval và tolerance.
8. Đối chiếu post documents và số dư.
9. Chọn nơi sửa: count, chứng từ nguồn, quy trình post hoặc cấu hình.
10. Kiểm thử sửa trong phạm vi được duyệt và lưu bằng chứng.

Không bắt đầu bằng đổi reason, tăng tolerance hoặc tạo adjustment ngược. Các thao tác đó có thể che nguồn sai.

### 16.2. Mô tả sự cố đủ rõ

Thay vì “kiểm kê làm tồn sai”, hãy ghi:

> KIEM-A tại P981/S001, unrestricted, EA; book PI 100 lúc 09:00 ngày 20/06. Count đầu 94; recount [số/năm/item] xác nhận 96, không có movement xen giữa. Approval [mã] cho −4 EA, giá S 100.000/EA. Sau post [số] live còn 92 EA. Cần truy document flow để phân biệt điều chỉnh trùng với movement khác trước khi ghi thêm.

Mô tả này giữ nguyên giả thuyết chờ kiểm tra, đồng thời cung cấp đủ định danh để truy chứng từ.

## 17. Bài tập tự giải

### Bài 1 — Count khác difference

Book 100 EA, đếm 96 EA. Nhân viên nhập −4 vào Counted Quantity vì đó là lượng thiếu. Nêu số đúng cần nhập và rủi ro. Nếu app từ chối số âm, có đủ căn cứ nói toàn ca đã được kiểm soát đúng không?

### Bài 2 — Zero count

KIEM-C book 10 EA, đã kiểm tra đủ phạm vi và thực bằng 0. Người nhập để trống vì cho rằng giống 0. Giải thích hai trạng thái và cách xác nhận zero trên app thực tế.

### Bài 3 — Recount trước post

KIEM-A book 100, count đầu 94, recount 96, chưa post difference. Tính chênh cuối. Có cần post −6 rồi +2 không? Cần kiểm tra liên kết nào giữa original và recount?

### Bài 4 — Net và gross

Dùng bộ cuối A −4 EA × 100.000, B +3 EA × 200.000, C −10 EA × 50.000. Tính net, gross, tổng thiếu và tổng thừa. Theo policy giả định, item nào vượt 300.000 và bộ có vượt 1.000.000 không?

### Bài 5 — Freeze và GR sau mốc

Book tại mốc 100, count 90, freeze 100. Sau đếm, GR 20 hợp lệ trước post. Tính difference tại mốc và live stock cuối. Vì sao lấy 90 − 120 sai trong điều kiện này?

### Bài 6 — Count đổi sau duyệt

Approval gắn count 94, sau đó recount 96. Người post muốn dùng approval cũ vì shortage giảm. Nêu cách xử lý và ca kiểm chứng phiên bản.

### Bài 7 — Tolerance và approval

User được post trong hạn mức kỹ thuật 1.500.000 nhưng chưa có kiểm tra/duyệt. Có được điều chỉnh không? Nếu chưa dùng workflow, Functional phải mô tả kiểm soát thật như thế nào?

### Bài 8 — Duyệt một phần

A và B được duyệt, C chờ. App có Post All Items. Nêu ca âm và bằng chứng nếu mass action vẫn post C.

### Bài 9 — Bút toán

Giữ S và không movement xen giữa. Lập đối ứng cho A, B, C và tính tổng tồn cuối. Chứng từ nào ghi lượng và chứng từ nào ghi tài khoản?

### Bài 10 — Sai sau post

Ca riêng đã post A từ 100 về 94, rồi xác minh đúng 96. Không có movement khác. Nếu quy trình hỗ trợ là PI mới, nhập count đúng và post, chênh sửa là bao nhiêu? Tổng tác động hai lần là gì? Vì sao không post thêm −4?

### Bài 11 — Timeout

UI không trả kết quả sau post. Liệt kê thứ tự tra cứu và điều kiện thử lại.

### Bài 12 — EWM và MM

EWM đã post thiếu 4 về ERP và có material document. Nhóm MM đề nghị thêm PI giảm 4 vì muốn “có chứng từ MM”. Đánh giá và nêu bằng chứng đóng chênh.

### Bài 13 — Nguồn chưa ghi

KIEM-B thừa 3. Điều tra xác nhận GR mua ngoài 3 EA đã nhận vật lý trước mốc nhưng chưa post. Có được post cả GR nguồn và excess PI +3 không? Cần xác lập lại book/count/cut-off thế nào?

### Bài 14 — Tổng không thay từng item

Net dự kiến −300.000, nhưng thực post A −6 EA, B +4 EA, C −10 EA. Tính net mới và chỉ ra từng sai lệch. Có thể chỉ dựa tổng để nghiệm thu không?

### Bài 15 — Kỳ đóng

Count ngày 30/06, chưa post đến khi kỳ 06 đóng. Người dùng đổi posting date 01/07. Nêu kiểm tra về PI year/count period, phép post kỳ trước, quyết định kế toán và approval trước khi tiếp tục.

## 18. Gợi ý đáp án và tự đối chiếu

### Đáp án 1

Counted Quantity đúng là 96 EA. Difference là −4 EA theo quy ước của bài. Nếu nhập −4 như số đếm, ý nghĩa dữ liệu sai ngay cả khi ứng dụng từ chối số âm; cần kiểm thử đầu vào hợp lệ 96, trạng thái count và difference trước khi kết luận.

Một lỗi từ chối số âm chỉ chứng minh điều kiện nhập đó bị chặn. Nó chưa chứng minh đúng stock key, freeze, approval hoặc post difference.

### Đáp án 2

Blank thường thể hiện chưa có kết quả; zero count là xác nhận đã đếm và thực bằng 0. Phải dùng chỉ báo/chức năng zero của app và mở lại để thấy item đã counted, zero đúng và difference −10 EA.

Không để trống hoặc xóa item vì không tìm thấy hàng. Cần bằng chứng đã kiểm tra đủ phạm vi và phê duyệt shortage tương ứng.

### Đáp án 3

Chênh cuối là 96 − 100 = −4 EA, giá trị dự kiến −400.000. Vì chưa post, chỉ post −4 theo item active của recount; không post −6 rồi +2.

Giữ liên kết original–recount, count đầu 94 và cuối 96. Xác nhận item gốc không còn dùng post và không mass post nhầm cả hai.

### Đáp án 4

- KIEM-A: −400.000.
- KIEM-B: +600.000.
- KIEM-C: −500.000.
- Net: −300.000.
- Gross: 400.000 + 600.000 + 500.000 = 1.500.000.
- Tổng thiếu: 900.000.
- Tổng thừa: 600.000.

Cả ba item đều vượt 300.000 về giá trị tuyệt đối; gross vượt 1.000.000. Theo policy giả định, cần các cấp duyệt nêu trong bài. Không dùng net để hạ cấp duyệt; tolerance kỹ thuật được kiểm chứng riêng.

### Đáp án 5

Difference của mốc là 90 − 100 = −10 EA. Live book sau GR là 120; post −10 làm live cuối 110, phù hợp 90 đã đếm + 20 nhận sau mốc trong điều kiện không có giao dịch khác.

90 − 120 = −30 trừ nhầm cả 20 EA hợp lệ đến sau lúc đếm. Không sửa count 90 thành 110 nếu count đúng mốc và freeze đúng cơ sở.

### Đáp án 6

Bộ được duyệt cần khớp count cuối, chứng từ/item active và giá trị. Trong policy bài, phải trình hoặc xác nhận lại phiên bản 96; không tự dùng quyết định cho 94.

Ca kiểm thử thay count sau duyệt phải chứng minh điểm ngăn hoặc bước kiểm tra được thực hiện. Nếu hệ thống cho post bằng approval cũ trái thiết kế, ghi FAIL và lưu giá trị trước/sau, người sửa, người post và chứng từ.

### Đáp án 7

Không thể suy từ khả năng kỹ thuật thành quyền nghiệp vụ. Thiếu hồ sơ kiểm tra/duyệt thì chưa đủ điều kiện post theo policy bài.

Nếu không dùng workflow tích hợp, Functional cần mô tả hồ sơ ngoài, liên kết PI/item/phiên bản, ai kiểm tra trước post, quyền/tolerance, cách ngăn đường bypass và bằng chứng giám sát. Không gọi kiểm tra thủ công là “SAP tự động chặn”.

### Đáp án 8

Thử Post All Items bằng tài khoản/quy trình thực khi C còn chờ. Kỳ vọng không post C theo thiết kế; A/B chỉ được xử lý nếu chức năng và tolerance cho phép đúng phạm vi.

Nếu C bị post, ghi FAIL, lưu status trước, danh sách được chọn, quyết định chỉ duyệt A/B, material/FI documents và số dư C sau. Không gỡ dấu chờ hoặc bổ sung chữ ký hồi tố để biến ca thành PASS.

### Đáp án 9

A: Nợ chi phí thiếu 400.000/Có tồn 400.000. B: Nợ tồn 600.000/Có đối ứng thừa 600.000. C: Nợ chi phí thiếu 500.000/Có tồn 500.000.

Tồn sau: A 9.600.000, B 10.600.000, C 0; tổng 20.200.000. Net giảm 300.000. Material document ghi biến động lượng, accounting document/journal entry ghi tài khoản khi stock được định giá theo điều kiện ca.

Không tạo một khoản phải trả nhà cung cấp từ các chênh lệch kiểm kê này. Không ghi giá chuẩn mới chỉ vì lượng thay đổi.

### Đáp án 10

Live sau lần sai là 94, count đúng ở mốc sửa là 96, nên chênh sửa +2 EA trong điều kiện không có movement khác. Tổng −6 + 2 = −4 EA; giá trị ròng −400.000 với giá ổn định.

Post thêm −4 sẽ làm lượng về 90 và sai thêm. Cần quy trình hỗ trợ đúng release, phê duyệt correction và liên kết chứng từ cũ/mới; không giả vờ lần post sai chưa từng xảy ra.

### Đáp án 11

Tra PI status, Difference Posted, material document, FI document, biến động tồn và log/job. Xác định rõ commit hay rollback. Nếu đã post thì không thử lại; nếu chưa post, giữ nguyên điều kiện và chỉ chạy bước còn thiếu theo quy trình.

Nếu kết quả chưa xác định, giữ ca ở trạng thái cần điều tra. Không dùng thời gian chờ hết hoặc thông báo UI làm bằng chứng duy nhất.

### Đáp án 12

Post thêm ở MM sẽ có nguy cơ điều chỉnh đôi cùng shortage. Cần truy EWM PI/count/recount, Difference Analyzer, message/log, ERP material document, FI và số dư ở hai hệ thống.

Khi ERP material document đã được tạo từ EWM, đó là chứng từ MM cần liên kết, không cần tạo thêm PI giảm 4. Nếu chưa khớp, tìm lỗi tích hợp/trạng thái thực thay vì bù số bằng tay.

### Đáp án 13

Không post cả GR nguồn và excess PI cho cùng 3 EA. Phải xác nhận receipt thật, ngày vật lý, posting date, quyền ghi nhận và ảnh hưởng tới cơ sở book của PI.

Sau khi xử lý giao dịch nguồn đúng quy trình, đánh giá lại difference theo mốc/freeze/book determination thực tế. Không tự thay count vì count 53 có thể vẫn là số thực đúng; phần cần giải thích là số sổ và cut-off. Chỉ post phần chênh còn thực sự tồn tại.

### Đáp án 14

A −6 × 100.000 = −600.000; B +4 × 200.000 = +800.000; C −10 × 50.000 = −500.000. Net vẫn −300.000.

Tuy nhiên, A đã giảm thừa 2 EA/200.000 và B đã tăng thừa 1 EA/200.000 so với bộ được duyệt. Hai sai lệch giá trị bù nhau nên tổng không phát hiện được. Ca vẫn FAIL; tồn cuối từng SKU và chứng từ phải khớp quyết định.

### Đáp án 15

Kiểm tra planned count date/fiscal year, count period, quy tắc post difference của sản phẩm, quyền/kỳ kế toán hiện mở và việc cho phép post kỳ trước. Chủ kế toán phải chọn cách xử lý hợp lệ, có phê duyệt và lưu ảnh hưởng báo cáo.

Không tự đổi ngày sang tháng 07 chỉ để bỏ lỗi. Nếu đổi ngày được phép theo quy trình, ghi đúng ý nghĩa ngày/mốc và đối chiếu số dư qua kỳ; không làm mất dấu count 30/06.

## 19. Điều kiện hoàn thành thực hành

Người học hoàn thành khi trình được một bộ hồ sơ có thể tái hiện:

1. Phạm vi, stock key và mốc kiểm kê rõ ràng.
2. Book quantity được giải thích đúng với freeze/block/cut-off.
3. Count đầu, zero count và recount được phân biệt.
4. Document gốc và recount không tạo điều chỉnh trùng.
5. Bộ số cuối tính đúng từng item, net và gross.
6. Quyết định duyệt gắn đúng phiên bản và phạm vi.
7. Quyền/tolerance được kiểm thử bằng hành vi thực.
8. Chỉ các item đủ điều kiện được post.
9. Material/FI documents và số dư cuối khớp.
10. Các item còn mở, correction hoặc nguyên nhân chưa xử lý có owner.

Không cần chạy mọi ứng dụng hoặc mọi biến thể của SAP để hoàn thành bài. Phải chọn đúng phạm vi triển khai và nói rõ phần nào đã được chứng minh. Nếu chỉ mới nhập count, báo cáo kết quả ở mốc đó; không ghi tồn/FI đã điều chỉnh.

## 20. Tài liệu tham khảo

Các nguồn phục vụ đối chiếu cơ chế sản phẩm. Bộ mã và số liệu kiểm kê của bài được đặt riêng cho đào tạo. Chọn tài liệu đúng sản phẩm/release khi áp dụng; không đưa một mức tolerance hoặc workflow của hệ thống khác vào dự án chỉ vì có ví dụ.

- [SAP Help — Physical Inventory](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/1e61bd534f22b44ce10000000a174cb4.html): phạm vi own/special stock, stock type và các phương pháp kiểm kê.
- [SAP Help — Create Physical Inventory Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/41fb067a30f94279ab5f5f299f02f615.html): tạo chứng từ và các lựa chọn book freeze/posting block.
- [SAP Help — Freezing the Book Inventory Balance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/91b21005dded4984bcccf4a69ae1300c/4561bd534f22b44ce10000000a174cb4.html): cơ sở book quantity khi có movement sau mốc.
- [SAP Help — Entering a Physical Inventory Count](https://help.sap.com/docs/PRODUCT_ID/91b21005dded4984bcccf4a69ae1300c/4261bd534f22b44ce10000000a174cb4.html): nhập kết quả và zero count.
- [SAP Help — Initiating a Recount](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/4e61bd534f22b44ce10000000a174cb4.html): chứng từ recount và liên kết xử lý.
- [SAP Help — Physical Inventory Analysis](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/3061bd534f22b44ce10000000a174cb4.html): chuỗi nhập count, recount và post difference.
- [SAP Help — Posting Inventory Differences](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/5161bd534f22b44ce10000000a174cb4.html): giới hạn kỳ, reason và tolerance của user group.
- [SAP Help — Physical Inventory: Differences](https://help.sap.com/docs/SAP_ERP/75c4b203fca64320b998cc04e2eb1468/fa9bc7536e8e2a4be10000000a174cb4.html): tác động lượng/giá trị và trường hợp non-valuated.
- [SAP Help — Manage Physical Inventory Documents](https://help.sap.com/docs/r/32da8359c8ee4e8b8e8c5e15cacba5aa/latest/en-US/24177b5796d40322e10000000a44147b.html): tra trạng thái, recount/post và follow-on documents trong app.
- [SAP KBA 3140804 — Error M7130 when reversing a Material Document](https://userapps.support.sap.com/sap/support/knowledge/en/3140804): ví dụ Public Edition về cách sửa kết quả PI đã post; kiểm tra phạm vi release trước áp dụng.
- [SAP Help — Physical Inventory trong EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/4cb4e7d54c1f1921e10000000a15822b.html): kiểm kê theo bin/product/HU và tích hợp.
- [SAP Help — Difference Analysis](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/4cb4e7d24c1f1921e10000000a15822b.html): Difference Analyzer, tolerance và posting về ERP.

Khi chuyển thành kịch bản dự án, lưu bảng ánh xạ mã thật, giả định khác bài, ca đã chạy và kết quả thực. Quyết định điều chỉnh phải truy được từ số đếm cuối qua phê duyệt đến từng chứng từ và số dư sau post.
