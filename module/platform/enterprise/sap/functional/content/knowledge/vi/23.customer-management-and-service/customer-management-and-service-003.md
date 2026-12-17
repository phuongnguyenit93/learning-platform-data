# Kiểm chứng catalog, giá, khuyến mại, thuế, khả dụng và ngày hứa giao của đơn qua kênh thương mại

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong phạm vi SAP Functional, kiểm chứng đơn qua kênh thương mại là chứng minh rằng điều khách hàng thấy, điều khách hàng chấp nhận và điều hệ thống thực hiện có cùng ý nghĩa nghiệp vụ. Một đơn có tổng tiền đúng nhưng sai biến thể sản phẩm vẫn sai. Một đơn có đủ hàng trong kho nhưng hứa ngày đến sớm hơn khả năng vận chuyển cũng sai. Một giao diện báo đặt hàng thành công nhưng chưa xác định được chứng từ bán hàng tương ứng chưa đủ bằng chứng để kết luận luồng đã hoàn tất.

Sau bài học, người học có thể:

- Xác định hệ thống quyết định catalog, giá, khuyến mại, thuế, khả dụng và ngày hứa giao trong một kiến trúc cụ thể.
- Giữ nguyên ngữ cảnh khách hàng, kênh, đơn vị tính, tiền tệ, địa chỉ và thời điểm khi đối chiếu dữ liệu.
- Kiểm tra xuyên suốt từ trang danh sách sản phẩm đến giỏ hàng, checkout, đơn thương mại và đơn bán hàng SAP.
- Tính kết quả mong đợi của một giỏ hàng có giá theo số lượng, hai cấp giảm giá, thuế và phí giao hàng.
- Phân biệt tồn vật lý, số lượng khả dụng, lượng được xác nhận và lịch giao từng phần.
- Ghi nhận sai lệch bằng chứng từ và dữ liệu đủ để nhóm chức năng xử lý.

Phạm vi chính là kiểm chứng chức năng trong quy trình bán hàng và dịch vụ khách hàng. Có thể cần phối hợp người phụ trách Commerce, SD, thuế, ATP và tích hợp, nhưng không lấy trạng thái kỹ thuật của thông điệp thay cho kết quả nghiệp vụ. Việc lập hóa đơn, ghi nhận doanh thu và đối chiếu kế toán là các bước tiếp theo cần có kiểm chứng riêng; tổng tiền đặt hàng trong bài không phải bằng chứng rằng doanh thu đã được ghi nhận.

Các mã tổ chức, sản phẩm, mức thuế và chính sách trong tình huống TM-31 bên dưới đều là dữ liệu học tập độc lập. Chúng không đại diện cho cấu hình mặc định của SAP hoặc quy định thuế của một quốc gia.

## 2. Sáu câu hỏi phải trả lời cho cùng một đơn

| Lớp kiểm chứng | Câu hỏi nghiệp vụ | Bằng chứng cần có |
|---|---|---|
| Catalog | Khách này được xem và mua đúng sản phẩm, biến thể, đơn vị nào? | Catalog version đang phục vụ khách, mã SKU, thuộc tính biến thể, phạm vi bán |
| Giá | Với khách này, số lượng này và thời điểm này, giá nào có hiệu lực? | Giá nguồn, đơn vị giá, thang số lượng, tiền tệ, ngày xác định giá |
| Khuyến mại | Điều kiện nào thỏa, ưu đãi nào thực sự áp dụng, được cộng dồn ra sao? | Mã quy tắc, thời hạn, điều kiện, kết quả áp dụng, số tiền giảm |
| Thuế | Cơ sở tính, thuế suất, cách hiển thị và làm tròn nào được áp dụng? | Địa chỉ liên quan, phân loại thuế, tax base, thuế từng dòng và phí |
| Khả dụng | Bao nhiêu đơn vị có thể được đáp ứng theo phạm vi kiểm tra đã chọn? | Nguồn khả dụng, địa điểm, thời điểm kiểm tra, số lượng yêu cầu và xác nhận |
| Ngày hứa giao | Số lượng nào đến tay khách vào ngày nào? | Loại ngày, lịch làm việc, vận chuyển, schedule line và chính sách giao |

Một ảnh chụp màn hình thường chỉ chứng minh một phần của một câu hỏi. Ví dụ, nhãn “Còn hàng” chưa chứng minh đủ 10 chiếc cho khách cụ thể vào thứ Tư. Dòng “Giảm 60.000” chưa chứng minh cùng khoản giảm đã được đưa sang đơn SAP. Phải liên kết các bằng chứng bằng mã giỏ hàng, mã đơn, dòng hàng, thời điểm và ngữ cảnh.

### Thuật ngữ dùng trong bài

| Thuật ngữ | Cách hiểu để kiểm chứng |
|---|---|
| Storefront | Kênh giao diện khách sử dụng để xem, chọn và đặt hàng |
| PLP | Trang danh sách, danh mục hoặc kết quả tìm kiếm sản phẩm |
| PDP | Trang chi tiết một sản phẩm hoặc biến thể |
| Cart | Giỏ hàng còn có thể thay đổi |
| Checkout | Bước xác nhận địa chỉ, giao hàng, thanh toán và chấp nhận điều kiện |
| Base store / site | Ngữ cảnh cửa hàng và website cần xác định riêng theo triển khai |
| Staged / Online | Phiên bản làm việc và phiên bản được phục vụ khách theo cấu hình catalog |
| Net / gross | Giá chưa gồm thuế / giá đã gồm thuế |
| Price unit | Số đơn vị mà một mức giá được quy định, chẳng hạn giá cho 100 chiếc |
| ATS / ATP | Khái niệm khả dụng để bán / khả năng đáp ứng; phải ghi rõ nguồn và thuật toán thực tế |
| Schedule line | Dòng lịch chứa thông tin số lượng và ngày liên quan trong chứng từ bán hàng |
| Requested / confirmed date | Ngày khách yêu cầu / ngày hệ thống xác nhận |

Không dùng ATS và ATP như hai nhãn thay thế tự do. Một dịch vụ Commerce tính khả dụng cục bộ, một snapshot của giải pháp khác và một lần kiểm tra S/4HANA có thể trả các kết quả khác nhau vì xét dữ liệu và thời điểm khác nhau.

## 3. Chốt kiến trúc trước khi lập kết quả mong đợi

### 3.1. Lập bảng nơi quyết định dữ liệu

Trong buổi chuẩn bị kiểm thử, điền bảng sau bằng cấu hình thực tế. “SAP” là câu trả lời quá rộng: phải chỉ rõ Commerce, S/4HANA hay dịch vụ khác, cùng phạm vi tính toán.

| Thành phần | Cần chốt |
|---|---|
| Sản phẩm và nội dung | Nguồn dữ liệu chủ; catalog phục vụ khách; quy trình publish/sync |
| Giá danh sách | Giá lưu trong Commerce, dữ liệu chỉ mục hay kết quả gọi trực tiếp backend |
| Giá giỏ hàng | Bộ tính giá nào; dùng khách hàng và ngày nào để xác định |
| Khuyến mại | Engine nào; có hỗ trợ chuyển kết quả sang hệ thống nhận đơn không |
| Thuế | Commerce, backend hoặc dịch vụ thuế; lúc nào có đủ địa chỉ để tính chính thức |
| Khả dụng | Kho nào, plant nào, kênh nào; snapshot hay kiểm tra trực tiếp |
| Ngày giao | Bộ lập lịch nào; ngày phản hồi biểu thị xuất kho hay đến khách |
| Tạo đơn | Đồng bộ hay bất đồng bộ; lúc nào cấp mã đơn đích và xác nhận cuối |
| Thay đổi sau đặt | Quy tắc tái định giá, tái kiểm tra khả dụng và thông báo khách |

Trong SAP S/4HANA Order Management Integration phiên bản tài liệu 2211, có các chức năng lấy giá và ATP từ S/4HANA, đồng thời việc tạo đơn có thể theo luồng đồng bộ hoặc bất đồng bộ. Không suy từ tên sản phẩm rằng dự án đang bật tất cả các chức năng đó. Cần đối chiếu đúng gói tích hợp và cấu hình đang dùng. [SAP — SAP S/4HANA Order Management Integration Features](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/47ad58c1a27447949aad8addbee46fca/ee05d85a69594ea49bd85c5ca637b984.html)

### 3.2. Hai nhánh cần tách biệt khi kiểm chứng giá

**Nhánh A — Commerce quyết định giá và gửi kết quả sang SAP theo luồng bất đồng bộ.** Người kiểm thử bắt đầu từ dữ liệu giá và kết quả tính giỏ hàng của Commerce, rồi kiểm tra ánh xạ các cấu phần sang chứng từ đích. Tài liệu SAP về ánh xạ giá và chi phí áp dụng cho tình huống Commerce pricing kết hợp asynchronous order management; các condition type nhận giá và chi phí cần tồn tại trong pricing procedure tương ứng. Không lấy mã condition của ví dụ làm quy tắc bắt buộc cho mọi dự án. [SAP — Mapping Price and Cost Values](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/8ce6157b995e418093b6e5410bcd74b2/da46f91e7f9f49a098f1e45dd3c9da80.html?locale=en-US&state=PRODUCTION&version=latest)

**Nhánh B — giỏ hàng lấy giá trực tiếp từ S/4HANA theo tích hợp hỗ trợ.** Nguồn kiểm chứng chính cho giá giỏ hàng là kết quả backend với đúng ngữ cảnh. Tuy nhiên, trang danh sách trong tích hợp này lấy giá từ Solr index, còn PDP, giỏ hàng và checkout có thể lấy giá trực tiếp. Vì vậy, danh sách và giỏ hàng không mặc nhiên có cùng độ mới. Tài liệu cũng nêu hạn chế về chi tiết voucher/khuyến mại và rủi ro khi backend tái định giá; phải xác minh thiết kế hỗ trợ ưu đãi trước khi đưa vào tiêu chí chấp nhận. [SAP — Synchronous Pricing](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/47ad58c1a27447949aad8addbee46fca/25ed7c0fd8904a38b3bb2001d0de96e1.html?locale=en-US&state=PRODUCTION&version=2211)

Các kiến trúc sử dụng CAR OAA, dịch vụ tồn kho riêng hoặc giải pháp tính thuế ngoài cần bảng nguồn và quy tắc riêng. Bài không giả định rằng những thành phần đó có mặt. Cũng không gộp đặc điểm của tích hợp synchronous order management đời cũ vào mọi luồng tạo đơn của tích hợp S/4HANA mới hơn.

### 3.3. Chuỗi đối chiếu nghiệp vụ

```mermaid
flowchart LR
    A["PLP: tìm và chọn SKU"] --> B["PDP: biến thể, giá, khả dụng"]
    B --> C["Cart: lượng mua, ưu đãi, tính lại"]
    C --> D["Checkout: địa chỉ, phí, thuế, lịch giao"]
    D --> E["Đơn thương mại: điều kiện khách đã chấp nhận"]
    E --> F["Đơn SAP: dòng hàng, điều kiện, xác nhận"]
    F --> G["Phản hồi về kênh: mã đơn và lịch giao"]
```

Sơ đồ thể hiện các điểm kiểm chứng, không quy định thông điệp kỹ thuật. Một dự án có thể tạo hoặc mô phỏng chứng từ backend sớm hơn. Điều cần giữ là: tại mỗi điểm, biết dữ liệu lấy từ đâu, được xác định khi nào và có giá trị cam kết ở mức nào.

## 4. Giữ nguyên ngữ cảnh khi so sánh

Một sai lệch chỉ có ý nghĩa khi hai phép tính dùng cùng đầu vào. Trước khi báo “giá Commerce khác giá SAP”, lập phiếu ngữ cảnh.

| Nhóm | Các trường cần ghi |
|---|---|
| Cửa hàng và kênh | Site, base store, kênh bán, quốc gia/thị trường, ngôn ngữ |
| Khách hàng | Khách đăng nhập hay guest; B2B unit; sold-to, ship-to, payer khi liên quan |
| Tổ chức SAP | Sales organization, distribution channel, division; plant dự kiến |
| Hàng hóa | SKU cụ thể, material đích, biến thể, catalog version |
| Số lượng | Lượng mua, đơn vị bán, đơn vị giá, quy đổi đơn vị |
| Tiền | Tiền tệ, số chữ số làm tròn, net/gross, phạm vi giá hiển thị |
| Thời gian | Thời điểm quan sát, múi giờ, ngày xác định giá/thuế/khả dụng |
| Giao hàng | Địa chỉ thực sự dùng, phương thức giao, pickup hay delivery, ngày khách yêu cầu |
| Ưu đãi | Nhóm khách, mã coupon/voucher, các quy tắc và phiên bản có hiệu lực |
| Kỹ thuật phục vụ đối chiếu | Mã giỏ hàng, mã đơn, mã yêu cầu tương quan, phiên bản giỏ hàng |

Ví dụ, khách B2B có giá thỏa thuận còn khách guest thấy giá công khai. So sánh hai giá mà bỏ qua đăng nhập sẽ tạo một lỗi giả. Ngược lại, nếu sau đăng nhập vẫn giữ giá guest trong giỏ hàng dù chính sách yêu cầu tính lại, đó là sai lệch cần ghi nhận.

Ngôn ngữ và tiền tệ là hai trường khác nhau. Việc đổi giao diện sang tiếng Anh không tự chứng minh rằng VND phải đổi thành USD. Địa chỉ hóa đơn và địa chỉ giao hàng cũng không được tùy ý thay nhau làm đầu vào thuế hoặc logistics.

Trong kiểm thử nhiều lần, đặt tên cho lần chạy, chẳng hạn TM31-R01. Với mỗi lần chạy lưu một bộ ngữ cảnh riêng. Không lấy ảnh PLP buổi sáng, giỏ hàng buổi chiều và kết quả SAP ngày hôm sau ghép thành một chuỗi có vẻ nhất quán.

## 5. Kiểm chứng catalog: xem đúng và mua đúng

### 5.1. Tách dữ liệu biên tập khỏi dữ liệu phục vụ khách

Một sản phẩm đã sửa trong Backoffice chưa đủ để kết luận khách đang thấy phiên bản mới. SAP Commerce hỗ trợ đồng bộ catalog version theo quan hệ nguồn–đích; có thể đồng bộ toàn bộ hoặc chọn category/product. Khi kiểm chứng, ghi đúng catalog version và sync job đã dùng, rồi xem dữ liệu đích. [SAP — Synchronizing Catalogs](https://help.sap.com/docs/SAP_COMMERCE/d0224eca81e249cb821f2cdf45a82ace/8c6a38118669101481bdf1303d70949e.html?locale=en-US)

Chuỗi kiểm tra đề xuất:

1. Xác định SKU và các thuộc tính nghiệp vụ phải xuất hiện: tên, màu, kích thước, quy cách, đơn vị bán, trạng thái được phép mua.
2. Xem phiên bản làm việc để biết thay đổi dự kiến.
3. Xem phiên bản phục vụ khách để biết thay đổi đã tới đúng đích chưa.
4. Xem danh sách/tìm kiếm và PDP bằng một phiên khách hàng thực.
5. Thêm đúng biến thể vào giỏ hàng; kiểm tra mã dòng hàng, không chỉ ảnh hoặc tên.
6. Đối chiếu SKU với material trong chứng từ nhận đơn.

Nếu chỉ danh sách còn cũ nhưng PDP đã mới, kiểm tra đường dữ liệu của search/index và cache theo thiết kế. Nếu PDP mới nhưng giỏ hàng dùng SKU khác, tập trung vào lựa chọn biến thể và ánh xạ mã. Nếu cả phiên bản đích cũng còn cũ, điều tra phạm vi đồng bộ trước khi yêu cầu xử lý giao diện.

### 5.2. Bảng tình huống catalog

| Tình huống | Cách kiểm chứng | Kết quả cần chứng minh |
|---|---|---|
| Sửa tên và đơn vị bán | So sánh phiên bản nguồn, đích, PLP, PDP, cart | Các điểm được yêu cầu cập nhật có cùng ý nghĩa |
| Sản phẩm cha và biến thể | Chọn hai màu/kích thước; ghi SKU cart | Mỗi lựa chọn đưa vào đúng SKU bán được |
| Hết thời hạn bán | Thử vào từ category, tìm kiếm và liên kết trực tiếp | Quy tắc cho xem/cho mua được thực thi trên các lối vào |
| Sản phẩm chỉ dành cho B2B unit | Thử hai tài khoản đã xác định | Quyền xem và quyền đặt đúng chính sách |
| Thay category | Kiểm tra category cũ, mới và tìm kiếm | Không nhầm trạng thái gán danh mục với trạng thái sản phẩm |
| Đổi bao gói | Kiểm tra nhãn, số lượng, UoM, giá và mapping | Không bán một thùng nhưng truyền một chiếc |
| Preview biên tập | So sánh với phiên khách bình thường | Không lấy preview làm bằng chứng đã công bố |

Không sửa trực tiếp dữ liệu đang phục vụ khách chỉ để làm cho ca kiểm thử “xanh”. Người kiểm thử phải tái hiện được đường cập nhật được duyệt. Nếu cần đồng bộ lại, ghi phạm vi, thời điểm và người thực hiện để tránh kết quả không thể giải thích.

### 5.3. Tiêu chí đạt của catalog

Tiêu chí đạt không chỉ là “tìm thấy sản phẩm”. Cần đúng SKU, đúng thuộc tính phân biệt, đúng phạm vi khách được mua và đúng đơn vị. Với thông tin ảnh hưởng giao dịch như quy cách 12 chiếc/thùng, sai catalog có thể dẫn đến sai giá và sai xác nhận số lượng ở các bước sau.

Bằng chứng tối thiểu cho một SKU gồm: mã catalog/version, ảnh hoặc dữ liệu PDP của phiên khách, mã dòng giỏ hàng và mã material/UoM đích. Mô tả “sản phẩm màu xanh” không đủ để truy vết nếu có nhiều loại màu xanh.

## 6. Kiểm chứng giá: từ mức giá nguồn đến thành tiền

### 6.1. Phải xác định một mức giá bằng đủ khóa

Một con số giá phải đi cùng tiền tệ, đơn vị, số lượng hiệu lực, khách hàng/nhóm giá và thời gian. Trong mô hình giá cục bộ Europe1, SAP mô tả PriceRow theo sản phẩm, lượng, người dùng và ngày; tài liệu cũng lưu ý không tự suy giá của biến thể từ giá sản phẩm cha. Vì vậy, kiểm chứng đúng SKU và ngữ cảnh chọn giá trước khi kiểm tra phép nhân. [SAP — Importing Products and Orders](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/aa417173fe4a4ba5a473c93eb730a417/8bdf595b86691014b902e0974f71491a.html)

Các câu hỏi cần có đáp án:

- Giá là cho 1 EA, 1 BOX hay 100 EA?
- Số lượng dùng xét bậc giá là lượng của dòng, tổng SKU, nhóm sản phẩm hay cơ sở khác?
- Khách đăng nhập có giá riêng không?
- Giá hiển thị ở PLP là giá của lượng 1, giá “từ”, hay giá của cấu hình mặc định?
- Đơn lấy ngày đặt, ngày yêu cầu giao hay một ngày xác định giá khác?
- Khi đổi địa chỉ hoặc phương thức giao, hệ thống có tính lại các cấu phần liên quan không?

### 6.2. Đơn vị giá và đơn vị bán

Nếu giá nguồn là 250.000 VND cho 100 EA và lượng mua là 20 EA, thành tiền trước giảm giá là:

```text
Thành tiền = 20 × 250.000 / 100 = 50.000 VND
```

Nếu kênh bán theo BOX và 1 BOX = 10 EA, người mua 2 BOX cũng tương ứng 20 EA. Tuy nhiên, không được bỏ đơn vị rồi truyền số lượng 2 với material/UoM EA. Việc giá trị tiền trông “hợp lý” không thể bù cho sai quy đổi.

Một bảng đối chiếu dòng nên có:

| Trường | Kênh thương mại | SAP nhận đơn |
|---|---|---|
| Mã hàng | SKU cụ thể | Material tương ứng |
| Lượng và đơn vị bán | Ví dụ 2 BOX | Lượng và sales unit được ánh xạ |
| Quy đổi | 10 EA/BOX | Quy đổi được áp dụng ở đích |
| Đơn vị giá | 100 EA hoặc 1 BOX | Pricing unit và condition unit tương ứng |
| Thành tiền trước giảm | Tính theo cùng cơ sở | Giá trị điều kiện/dòng tương ứng |

### 6.3. Giá theo lượng và thời gian

Kiểm tra ít nhất ba điểm quanh một ngưỡng: ngay dưới, bằng và ngay trên ngưỡng. Nếu bậc giá chuyển tại 10 EA, cần thử 9, 10 và 11. Không dùng một lượng 20 rồi kết luận mọi thang giá đúng.

Với thay đổi theo thời gian, ghi múi giờ và ngày xác định giá của ứng dụng. SAP có các giá, giảm giá và thuế phụ thuộc khoảng ngày; việc các khoảng hiệu lực chồng lấn có thể làm lựa chọn giá không được bảo đảm theo cách người thiết kế mong muốn. Kiểm tra dữ liệu trùng khoảng thay vì chữa bằng cách sửa tổng tiền của đơn. [SAP — Time-Dependent Prices and Discounts](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/aa417173fe4a4ba5a473c93eb730a417/15eebf2f6e02447dbcefb35096dfadc5.html)

Không áp dụng máy móc cách xác định hiệu lực của PriceRow cho rule khuyến mại. Hai loại dữ liệu có thể dùng các trường và cơ chế hiệu lực khác nhau. Trong ca kiểm thử, viết rõ sự kiện nào gây tính lại và mốc nào được dùng cho từng thành phần.

### 6.4. Net, gross và các tổng trung gian

SAP Commerce có thiết lập Net ở base store để xác định cách hiển thị giá chưa gồm hoặc đã gồm thuế. Khi so sánh hai cửa hàng, phải đọc thiết lập này cùng giá trị giao dịch thực tế. [SAP — Base Store Management](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/4f55aad5e42f4ff68d24e803adfd259c.html)

Trong mô hình học tập chỉ có một thuế suất r:

```text
Nếu đã biết giá net:
    Thuế = net × r
    Gross = net + thuế

Nếu đã biết giá gross:
    Net = gross / (1 + r)
    Thuế đã nằm trong gross = gross - net
```

Đó là quan hệ số học cho mô hình đơn giản. Với nhiều loại thuế, cơ sở tính khác nhau hoặc dịch vụ thuế riêng, phải dùng quy tắc đã được phê duyệt của dự án.

Đừng chỉ so “total” vì cùng nhãn có thể mang phạm vi khác nhau. Đặt tên rõ cho subtotal trước giảm giá, giá trị hàng sau giảm, phí vận chuyển, phí thanh toán, thuế và số phải thanh toán. Khoản giảm đã được trừ ở dòng hàng không được trừ lần nữa khi cộng tổng đầu đơn.

## 7. Kiểm chứng khuyến mại: điều kiện thỏa khác với thông điệp quảng bá

### 7.1. Tách điều kiện, hành động và kết quả áp dụng

Một banner “mua từ 1.400.000 được giảm 60.000” chưa nói đủ về quy tắc. Phải xác định:

| Thành phần | Nội dung cần chốt |
|---|---|
| Phạm vi | Website/base store, nhóm khách, SKU/category, loại đơn |
| Hiệu lực | Đã publish chưa, thời điểm bắt đầu/kết thúc, múi giờ |
| Điều kiện tiền | Trước/sau giảm sản phẩm; có gồm thuế hoặc phí giao không |
| Điều kiện lượng | Lượng dòng, lượng nhóm hàng, số bộ hợp lệ |
| Hành động | Giảm dòng, giảm giỏ, quà, đổi phương thức giao hoặc cấp coupon |
| Cộng dồn | Nhóm exclusive/non-exclusive, ưu tiên, giới hạn số lần |
| Coupon/voucher | Định danh, quyền dùng, số lần dùng, ràng buộc khách và vòng đời |
| Kết quả | Rule nào thực sự chạy; giảm vào dòng nào; số tiền cuối |

SAP Promotion Engine biểu diễn điều kiện và hành động; rule group kiểm soát khả năng cùng áp dụng, còn ưu tiên kiểm soát thứ tự. Một exclusive group không đồng nghĩa tất cả ưu đãi trong toàn bộ cửa hàng đều loại trừ nhau. [SAP — Promotion Rule Groups](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/19de896a9aa64864a094bf7c5eb56068.html)

### 7.2. Kiểm tra ranh giới và tính lại

Với một ưu đãi theo ngưỡng, thử giỏ ngay dưới, đúng và trên ngưỡng, rồi thay lượng để đi qua ngưỡng theo cả hai hướng. Kiểm tra ưu đãi bị gỡ khi điều kiện không còn thỏa. Nếu có mã, kiểm tra nhập đúng, nhập sai, xóa mã, hết hiệu lực và dùng lại theo chính sách.

Tài liệu SAP về order threshold promotion hướng dẫn công bố rule và khuyến nghị giới hạn thực thi bằng 1 đối với giảm ở cấp giỏ trong ví dụ này. Khi kiểm thử, cần chứng minh giảm một lần hay nhiều lần theo hành động và cấu hình cụ thể. [SAP — Creating an Order Threshold Promotion](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/ef5c0d12e564404f881577a6b6c6bf7a.html)

Ví dụ kiểm chứng tính lại:

1. Giỏ đủ ngưỡng, ưu đãi xuất hiện và số tiền thực sự giảm.
2. Xóa một món làm tổng xuống dưới ngưỡng, ưu đãi được tính lại theo chính sách.
3. Thêm lại món, ưu đãi trở lại với số tiền đúng.
4. Đổi khách hoặc đơn vị B2B, kiểm tra quyền hưởng ưu đãi.
5. Sang checkout và đặt đơn, kiểm tra khoản giảm không mất hoặc bị áp dụng hai lần.

Có thể xem chi tiết promotion đã áp dụng vào một cart trong Backoffice, gồm mã promotion, sản phẩm và giá trị giảm. Đây là bằng chứng hữu ích để phân biệt “rule không chạy” với “rule đã chạy nhưng kết quả hiển thị hoặc mapping sai”. [SAP — Viewing Promotions Applied to a Cart](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/68efa849eef143898e129af08f32cbac.html)

### 7.3. Phân bổ giảm cấp đơn

Khi cần chuyển giảm cấp giỏ xuống dòng để đối chiếu thuế và điều kiện đích, chốt thuật toán phân bổ. Ví dụ, một thiết kế có thể chia theo giá trị hàng sau giảm sản phẩm, làm tròn VND và đưa chênh lệch còn lại vào dòng đã quy định.

Phải thỏa bất biến:

```text
Tổng phân bổ giảm các dòng = Tổng giảm cấp đơn
Tổng giá trị dòng sau mọi giảm = Tổng hàng sau mọi giảm
```

Không ép hai hệ thống phải có cùng số tiền phân bổ từng dòng nếu hợp đồng giao tiếp cho phép một phương pháp khác. Khi đó vẫn phải chứng minh tổng đúng, thuế đúng, cách hoàn trả/đổi hàng đáp ứng thiết kế và sai khác phân bổ đã được chấp nhận. Nếu thiết kế yêu cầu cùng kết quả từng dòng thì chênh một đơn vị tiền cũng cần giải thích theo chính sách làm tròn.

## 8. Kiểm chứng thuế và phí trong ngữ cảnh của đơn

### 8.1. Thu thập đầu vào trước khi so thuế

Tập đầu vào phải lấy từ thiết kế thuế được duyệt, có thể bao gồm địa chỉ giao/nhận hóa đơn, địa điểm xuất hàng, loại sản phẩm, phân loại khách, tình trạng miễn thuế và ngày xác định thuế. Người kiểm thử không tự chọn trường địa chỉ thuận tiện nhất rồi coi là cơ sở chuẩn.

Lập bảng cho từng khoản:

| Khoản | Trước hay sau giảm | Có chịu thuế theo ca này? | Thuế suất/nguồn xác định | Quy tắc làm tròn |
|---|---|---|---|---|
| Hàng A | Sau giảm sản phẩm và phần giảm đơn | Theo dữ kiện ca | Theo cấu hình ca | Theo dòng |
| Hàng B | Sau phần giảm được phân bổ | Theo dữ kiện ca | Theo cấu hình ca | Theo dòng |
| Vận chuyển | Theo phí cuối đã chọn | Theo dữ kiện ca | Có thể khác hàng | Theo khoản phí |
| Phí thanh toán | Theo phương thức chọn | Theo dữ kiện ca | Có thể khác vận chuyển | Theo cấu hình |

Đây là khuôn ghi nhận, không phải quy tắc pháp lý. Nếu dự án chưa chốt cơ sở tính hay nguồn thuế, chưa thể tạo một oracle đáng tin cậy cho ca thuế.

### 8.2. Các phép kiểm tra chức năng

- Trước khi có địa chỉ, phân biệt số thuế ước tính với số thuế đã tính theo địa chỉ đầy đủ.
- Đổi ship-to và chứng minh hệ thống tính lại các khoản bị ảnh hưởng.
- Giữ nguyên địa chỉ nhưng đổi phương thức giao, kiểm tra phí và thuế liên quan.
- Thêm/xóa voucher và kiểm tra tax base có thay đổi theo chính sách đã chốt.
- Kiểm tra net/gross bằng một giỏ chỉ có một dòng, rồi mở rộng nhiều dòng.
- So cách làm tròn theo dòng với theo tổng bằng ca có phần lẻ.
- Khi dịch vụ quyết định thuế lỗi, quan sát trạng thái thực tế: giữ giỏ, chặn xác nhận hay dùng cơ chế dự phòng đã duyệt.

Không chấp nhận sự thay đổi từ “không lấy được thuế” thành “thuế bằng 0” nếu thiết kế không quy định như vậy. Số 0 là một kết quả nghiệp vụ cần có căn cứ, khác với dữ liệu chưa được tính.

### 8.3. Phát hiện kiểu sai bằng hình dạng chênh lệch

Với mô hình một thuế suất 10% của bài:

- Chênh đúng 10% giá trị net thường gợi ý nhầm net/gross hoặc bỏ/thêm thuế.
- Chênh bằng phí giao cộng thuế của phí gợi ý bỏ sót hoặc tính hai lần phí.
- Chênh 6.000 khi bỏ một giảm net 60.000 gợi ý tax base chưa được cập nhật, nếu mọi điều kiện khác giữ nguyên.
- Chênh 1 VND giữa tổng thuế dòng và thuế trên tổng cần kiểm tra cách làm tròn.

Các mẫu trên chỉ hướng điều tra. Kết luận vẫn phải dựa vào dữ liệu từng thành phần, không dùng một tỷ lệ chênh để tự sửa chứng từ.

## 9. Kiểm chứng khả dụng: số lượng nào, ở đâu, vào lúc nào?

### 9.1. Tồn vật lý chưa phải khả dụng cho đơn này

Một kho có 12 chiếc không tự chứng minh một đơn mới có thể nhận 12 chiếc. Một phần có thể đã được phân bổ cho nhu cầu khác, nằm ngoài phạm vi bán, thuộc địa điểm không phục vụ địa chỉ đang chọn hoặc chưa đáp ứng điều kiện giao. Ngược lại, một đơn có thể được xác nhận bằng nguồn hàng tương lai dù tồn hiện tại chưa đủ.

Trong SAP S/4HANA, Product Availability Check xác định ngày và lượng có thể đáp ứng; phạm vi kiểm tra quyết định các loại tồn và chứng từ được xét. Vì vậy, cùng một material nhưng khác plant, thời điểm hoặc phạm vi kiểm tra có thể cho kết quả khác. [SAP — Product Availability Check (CA-ATP-PAC)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/86990a56d448792de10000000a44538d.html)

Các số phải ghi riêng:

| Số liệu | Ví dụ ý nghĩa | Không được suy thành |
|---|---|---|
| Tồn vật lý | Số được ghi nhận tại kho | Toàn bộ đều bán được cho khách này |
| Khả dụng tại thời điểm kiểm tra | Kết quả theo nguồn và phạm vi cụ thể | Đã được giữ cho khách đến mọi thời điểm |
| Lượng yêu cầu | Khách muốn mua 10 EA | Hệ thống đã xác nhận 10 EA đúng ngày |
| Lượng xác nhận | Có thể đáp ứng từng phần theo lịch | Đã xuất kho hoặc đã giao |
| Lượng chưa xác nhận | Chưa có xác nhận phù hợp | Chắc chắn bị hủy, nếu chưa có quyết định đó |

### 9.2. Nhãn, snapshot và kiểm tra trực tiếp

Stock Management của Commerce có thể cung cấp trạng thái như In Stock, Low Stock, Out Of Stock; tài liệu Accelerator cũng mô tả các nguồn warehouse gắn base store hoặc point of service và việc đưa trạng thái tồn vào chỉ mục. Trạng thái tổng quát phù hợp cho hiển thị nhanh nhưng không thay thế phép kiểm tra đủ lượng của đơn. [SAP — Stock Management](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/7e47d40a176d48ba914b50957d003804/8aef948986691014bd5bbb9f2ecfb33f.html)

Tại mỗi bước, hỏi:

- Dữ liệu được tính ngay hay lấy từ bản cập nhật trước?
- Có xét lượng khách đang mua không?
- Đang xét delivery hay pickup, warehouse hoặc point of service nào?
- Có xét đúng plant và ngày yêu cầu không?
- Đã có kết quả từng phần hay chỉ một cờ “còn hàng”?
- Có giới hạn kênh, khách, phân bổ hoặc bảo vệ nguồn cung trong cấu hình này không?

Nếu PLP có cờ “còn hàng” còn kiểm tra trực tiếp trả 8 trong 10 chiếc, chưa đủ để khẳng định một trong hai phép tính sai. Trước tiên phải đối chiếu ngữ nghĩa và thời điểm. Tuy nhiên, nếu checkout biến cờ tổng quát đó thành lời hứa giao đủ 10 chiếc mà bỏ kết quả chi tiết, đó là vấn đề ở luồng nghiệp vụ.

### 9.3. Kiểm tra khả dụng và giữ chỗ phải có vòng đời rõ

Không kết luận đã giữ hàng chỉ từ việc đọc số khả dụng hoặc thêm vào giỏ. Cũng không kết luận mọi phép ATP đều không có tác động giữ lượng. Tùy API và phạm vi, có thể có reserve cục bộ, giữ tạm, temporary quantity assignment hoặc nhu cầu từ chứng từ đã lưu.

SAP Commerce có các thao tác reserve/release trong Stock Service. Việc dịch vụ hỗ trợ các thao tác đó chưa chứng minh storefront của dự án gọi chúng ở bước nào. Người kiểm thử cần xác nhận điểm giữ, điểm giải phóng và cách xử lý hủy/thất bại theo thiết kế thực tế. [SAP — About Stock Service](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/7e47d40a176d48ba914b50957d003804/8c63e4ad8669101480079df9ecbfcc6f.html?locale=en-US&state=PRODUCTION&version=v2211)

Một ca đồng thời cần quan sát cả hai phiên:

1. Hai khách kiểm tra cùng một SKU và cùng nguồn khả dụng.
2. Xác định phiên nào đã tạo nhu cầu hoặc giữ lượng trước.
3. Đặt đơn phiên thứ hai mà không lấy lại dữ kiện của phiên thứ nhất.
4. Kiểm tra tổng lượng được xác nhận theo chính sách và nguồn cung.
5. Nếu có giữ tạm, kiểm tra hết hạn, hủy giỏ hoặc lỗi đặt đơn có giải phóng đúng không.
6. Đối chiếu nhu cầu/giữ chỗ còn lại để phát hiện cộng hai lần hoặc giải phóng thiếu.

Kỳ vọng không nhất thiết là chặn toàn bộ đơn thứ hai. Thiết kế có thể trả xác nhận một phần hoặc ngày muộn hơn. Điều cần chứng minh là kết quả có căn cứ, không hứa cùng một nguồn cung cho hai nhu cầu một cách trái chính sách.

## 10. Kiểm chứng ngày hứa giao

### 10.1. Xác định loại ngày trước khi so sánh

| Loại ngày | Câu hỏi |
|---|---|
| Ngày khách yêu cầu | Khách muốn nhận vào ngày nào? |
| Ngày sẵn sàng vật tư | Từ ngày/giờ nào lượng hàng có thể tham gia đáp ứng? |
| Ngày picking/packing | Kho cần bắt đầu hoặc hoàn thành xử lý khi nào? |
| Ngày xuất/giao cho vận chuyển | Hàng rời điểm xuất theo lịch nào? |
| Ngày đến khách | Khách dự kiến/được xác nhận nhận hàng khi nào? |
| Khoảng thời gian hiển thị | “2–3 ngày” tính từ thời điểm nào và theo lịch nào? |

Không so ngày ship của backend với nhãn “nhận hàng” của storefront rồi coi chúng là cùng trường. Khi API trả ngày không có giờ, cần biết múi giờ và cách diễn giải; không tự bổ sung 00:00 UTC rồi chuyển thành một ngày địa phương khác.

### 10.2. Lập lịch theo dữ liệu được cấu hình

Ngày đến phụ thuộc các bước và lịch liên quan, không chỉ phụ thuộc ngày nhập hàng. Khi dựng oracle, ghi rõ:

- Lịch làm việc của kho, điểm xuất, hãng vận chuyển và điểm nhận nếu có.
- Thời gian picking, packing, loading và vận chuyển.
- Giờ chốt nhận đơn/chuyến xe.
- Múi giờ và cách xử lý ngày nghỉ.
- Cho phép giao từng phần, giao đủ một lần hoặc delivery group.
- Quan hệ giữa yêu cầu của khách và ngày hệ thống xác nhận.

Tài liệu SAP mô tả scheduling trong kiểm tra khả dụng có thể tính lùi/tính tiến với thời gian picking, packing, loading và transportation. Mô hình hai bước đơn giản trong ca TM-31 chỉ là oracle học tập; khi áp dụng vào dự án phải dùng lịch và thời lượng đã cấu hình. [SAP — Product Availability Check (CA-ATP-PAC)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/86990a56d448792de10000000a44538d.html)

### 10.3. Lượng và ngày phải đi thành cặp

Với dòng yêu cầu 10 EA, phản hồi “ngày 13/01” chưa đủ nếu chỉ 8 EA có thể đến ngày đó. Bảng lịch cần thể hiện:

| Dòng | Lượng yêu cầu | Lượng được xác nhận | Ngày đến theo xác nhận |
|---|---:|---:|---|
| 10 | 10 EA | 8 EA | 13/01 |
| 10 | — | 2 EA | 15/01 |

Nếu kênh chỉ cho phép hiển thị một ngày, chính sách phải quy định cách biểu diễn, chẳng hạn ngày giao đủ cuối cùng kèm thông báo giao từng phần. Không tự chọn ngày sớm nhất của bất kỳ schedule line nào rồi dùng cho toàn dòng.

Nếu một lần kiểm tra có 8 đúng hạn và 2 chưa xác nhận, phải để phần 2 ở trạng thái chưa xác nhận. Không tạo một ngày suy đoán chỉ để giao diện luôn có dữ liệu. Trong SAP, có thể xem các tình trạng xác nhận và chi tiết schedule line của đơn bán hàng trong ứng dụng phù hợp; chọn ứng dụng theo phiên bản hệ thống đang dùng. [SAP — Functional Details: Manage Sales Orders Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e7f14402cf5846b4b3d0d677c15414b1.html?locale=en-US)

## 11. Tình huống thực hành TM-31: đơn B2B có giảm giá và giao từng phần

### 11.1. Hợp đồng nghiệp vụ của môi trường học tập

TM-31 là một tình huống độc lập, sử dụng **nhánh Commerce quyết định giá với tạo đơn SAP bất đồng bộ**. Các điều kiện sau là giả định đã được phê duyệt cho bài tập:

1. Commerce xác định giá, promotion, thuế và phí; kết quả đã chấp nhận được gửi sang SAP bằng mapping của dự án.
2. Backend nhận các cấu phần đã thỏa thuận; trong ca chính không có tái định giá làm thay đổi tổng tiền. Ca tái định giá là một biến thể cần kiểm tra riêng.
3. Khả dụng và lịch giao lấy từ lần kiểm tra S/4HANA với đúng material, plant và lượng. Bài không giả định tên một giải pháp aATP cụ thể đã được kích hoạt.
4. Thêm vào giỏ và kiểm tra trước đặt đơn không giữ lượng lâu dài trong thiết kế của ca này. Khi lưu đơn SAP, nhu cầu và xác nhận được tạo theo cấu hình ca.
5. Khách cho phép giao từng phần. Kênh phải hiển thị lượng/ngày của từng phần.
6. Trước phản hồi tạo đơn SAP, trạng thái là “Đã tiếp nhận, chờ xác nhận SAP”. Lịch từ kiểm tra trước đặt được ghi rõ là dự kiến. Sau phản hồi, kênh thể hiện lịch xác nhận.
7. Không có phí thanh toán. Không có nguồn hàng hay nhu cầu khác ngoài dữ kiện nêu dưới.
8. Các biến thể bài tập đều bắt đầu lại từ dữ liệu gốc, trừ khi đề nói rõ là chuỗi thay đổi.

Đây là hợp đồng của môi trường học tập, không phải khẳng định SAP tự có sẵn mọi ánh xạ, trạng thái hoặc quy trình này.

### 11.2. Ngữ cảnh giao dịch cố định

| Trường | Giá trị |
|---|---|
| Lần chạy chính | TM31-R01 |
| Thời điểm kiểm tra | 11/01/2027 lúc 10:00, Asia/Ho_Chi_Minh, UTC+07:00 |
| Site / base store | tm31-b2b / TM31-NET |
| Chế độ giá | Net, VND, làm tròn đến 1 VND |
| Ngôn ngữ | vi |
| Khách / B2B unit | KH-431 / U-431 |
| Sold-to / ship-to học tập | ST-431 / SH-431-A |
| Khu vực giao | Z-A |
| Sales area | T100 / 20 / 00 |
| Plant / điểm xuất | P110 / SP11 |
| Product catalog phục vụ khách | TM31ProductCatalog:Online |
| Đơn vị bán và đơn vị giá | EA; các giá bên dưới cho 1 EA |
| Phương thức giao | STD |
| Ngày khách yêu cầu nhận | 13/01/2027 |
| Chính sách giao | Cho phép giao từng phần |
| Mã ưu đãi nhập | SAVE60 |

SH-431-A là địa chỉ giả lập hợp lệ của khu vực Z-A. Không cần dữ liệu cá nhân thật để làm bài. Khu vực Z-A chỉ dùng làm khóa quyết định thuế và giao trong môi trường học tập.

### 11.3. Sản phẩm và giá

| SKU | Material đích | Mô tả | Số lượng mua | Giá net có hiệu lực |
|---|---|---|---:|---:|
| CB-200-BL | MAT-3101 | Cáp loại 200, màu xanh | 10 EA | 120.000 VND/EA khi 1–9 EA; 114.000 VND/EA từ 10 EA |
| PK-050 | MAT-3102 | Phụ kiện loại 050 | 5 EA | 80.000 VND/EA |

Cả hai SKU được phép bán cho U-431 trong Online. Màu xanh là biến thể có mã CB-200-BL; sản phẩm cha CB-200 không được dùng thay mã biến thể khi tạo đơn. Giá của ca áp dụng theo lượng trên từng dòng SKU, không cộng lượng CB-200-BL và PK-050 để xét bậc giá.

PLP hiển thị giá của CB-200-BL cho lượng 1 là 120.000 VND, có chú thích giá theo lượng. Khi khách chọn 10 EA, giỏ phải dùng 114.000 VND/EA trước promotion. Chênh này là hành vi mong đợi của ca.

### 11.4. Quy tắc ưu đãi của ca

| Mã rule | Điều kiện | Hành động | Cộng dồn và thời gian |
|---|---|---|---|
| P10 | SKU CB-200-BL, khách U-431 | Giảm 10% giá trị dòng sau chọn bậc giá | Nhóm G-PROD; được cộng với C60; hiệu lực trong tháng 01/2027 |
| C60 | Có mã SAVE60; tổng hàng sau P10, trước thuế/phí, từ 1.400.000 VND | Giảm 60.000 VND net cấp giỏ, một lần | Nhóm G-CART exclusive; được chọn trước FSHIP theo ưu tiên ca |
| FSHIP | Cùng ngưỡng hàng như C60 | Miễn phí giao STD | Cùng G-CART; không áp dụng khi C60 đã được chọn |

Mã SAVE60 trong ca là mã kích hoạt giảm giá, không phải phương tiện thanh toán hoặc tiền đã nạp. C60 có hiệu lực từ 11/01/2027 00:00 đến trước 11/01/2027 18:00 theo UTC+07:00. Tại đúng 18:00, ca quy định C60 hết hiệu lực. Quy tắc này được viết rõ để người học không phải đoán tính bao gồm của mốc kết thúc.

Phân bổ C60: chia theo tỷ lệ giá trị hai dòng sau P10; làm tròn phần CB-200-BL đến VND gần nhất; phần còn lại đưa cho PK-050. Đây là thuật toán của bài, cần được triển khai/ánh xạ tương ứng nếu dùng trong hệ thống thực hành.

### 11.5. Thuế và phí giả lập

- Khu vực Z-A: thuế học tập 10% cho hàng sau mọi khoản giảm và cho phí STD.
- Phí STD khi không được miễn: 30.000 VND net.
- Không có phí thanh toán hoặc khoản cộng khác.
- Thuế được tính và làm tròn đến VND ở từng dòng và ở phí giao.
- Không có thuế lũy kế hay cơ sở tính đặc biệt.
- Trong ca thay địa chỉ sang Z-B, thuế học tập là 5% cho cùng các khoản; giá net và phí STD giữ nguyên.

Các mức 10% và 5% chỉ phục vụ phép tính của bài, không phải hướng dẫn áp dụng thuế thực tế.

### 11.6. Nguồn khả dụng và lịch làm việc

| SKU | Nguồn sẵn sàng | Dữ kiện phục vụ ca |
|---|---|---|
| CB-200-BL | 8 EA từ 11/01/2027 10:00 | Tồn vật lý 12 EA; 4 EA đã thuộc nhu cầu khác, nên 8 EA khả dụng cho ca |
| CB-200-BL | Thêm 4 EA từ 13/01/2027 08:00 | Nguồn bổ sung được phép dùng để xác nhận |
| PK-050 | 20 EA từ 11/01/2027 10:00 | Không có nhu cầu cạnh tranh khác |

Lịch học tập:

- Làm việc thứ Hai đến thứ Sáu; thứ Bảy, Chủ nhật nghỉ; không có ngày lễ trong khoảng bài.
- Khi lượng hàng sẵn sàng, picking/packing hoàn tất sau 1 ngày làm việc, cùng giờ.
- Loading không cộng thêm ngày trong mô hình này.
- Chuyến giao rời điểm xuất trong ngày hoàn tất xử lý nếu trước 16:00.
- Vận chuyển mất 1 ngày làm việc từ ngày rời điểm xuất.
- Không có chậm trễ khác; mọi mốc đều theo UTC+07:00.

Ví dụ: sẵn sàng thứ Hai 11/01 lúc 10:00 → xử lý xong thứ Ba 12/01 lúc 10:00 → xuất ngày 12/01 → đến thứ Tư 13/01. Sẵn sàng thứ Tư 13/01 lúc 08:00 → xuất thứ Năm 14/01 → đến thứ Sáu 15/01.

PLP chỉ có nhãn “Còn hàng” từ chỉ mục. Nhãn này không cam kết 10 EA vào ngày 13/01. Trước đặt đơn, phép kiểm tra chi tiết và sau đặt đơn, xác nhận SAP mới cung cấp các cặp lượng/ngày cần dùng.

## 12. Thực hiện ca chính và lập kết quả mong đợi

### 12.1. Trình tự chạy TM31-R01

**Bước 1 — Chốt dữ liệu và ngữ cảnh.** Đăng nhập KH-431, chọn U-431, xác nhận site/base store, VND, net và SH-431-A. Ghi thời điểm 11/01/2027 10:00. Nếu giỏ cũ có dữ liệu khác, không dùng làm ca gốc nếu chưa xác định được trạng thái.

**Bước 2 — Kiểm tra catalog.** Tìm CB-200-BL và PK-050 từ PLP, mở PDP, đối chiếu quy cách và SKU. Chứng minh khách đang xem Online. Đặt 10 EA CB-200-BL và 5 EA PK-050 vào giỏ, ghi mã cart.

**Bước 3 — Kiểm tra giá và ưu đãi.** Xác nhận bậc 114.000 VND của CB-200-BL, P10 đã áp dụng, nhập SAVE60, kiểm tra C60 được chọn và FSHIP không cùng áp dụng. Lưu kết quả promotion và tổng trung gian.

**Bước 4 — Hoàn tất đầu vào checkout.** Chọn SH-431-A, STD và ngày yêu cầu nhận 13/01/2027. Kiểm tra 30.000 VND phí net, thuế từng thành phần, tổng thanh toán và các phần giao dự kiến. Nếu thay địa chỉ/phương thức giao, phải quan sát tính lại trước khi xác nhận.

**Bước 5 — Đặt đơn một lần.** Ghi mã đơn thương mại, thời điểm, mã tương quan. Trạng thái trước khi SAP phản hồi phải đúng hợp đồng ca. Không dùng nút đặt thêm lần nữa chỉ vì chưa thấy mã SAP.

**Bước 6 — Đối chiếu đích.** Khi SAP tạo đơn, ghi mã sales order, các dòng, material, đơn vị, điều kiện giá/giảm/phí/thuế và schedule line. Kiểm tra mapping giữa dòng Commerce với dòng SAP; số thứ tự không nhất thiết giống nhau.

**Bước 7 — Kiểm tra phản hồi về kênh.** Mở chi tiết đơn và xem xác nhận: mã SAP, số phải thanh toán, lượng và ngày giao từng phần. Kiểm tra nội dung mà bộ phận dịch vụ khách hàng sẽ dùng khi tra cứu đơn.

### 12.2. Kết quả tiền của ca chính

Tính theo đúng thứ tự đã chốt:

```text
CB-200-BL:
    Giá trị theo bậc lượng = 10 × 114.000 = 1.140.000
    P10                  = 1.140.000 × 10% = 114.000
    Sau P10              = 1.026.000

PK-050:
    Giá trị hàng          = 5 × 80.000 = 400.000

Cơ sở xét ngưỡng C60      = 1.026.000 + 400.000 = 1.426.000
C60                      = 60.000, vì 1.426.000 >= 1.400.000
Hàng sau mọi giảm        = 1.426.000 - 60.000 = 1.366.000
Phí giao STD net         = 30.000
Tổng net chịu thuế       = 1.396.000
Thuế                     = 139.600
Phải thanh toán          = 1.535.600 VND
```

Phân bổ giảm cấp giỏ:

```text
Phần cho CB-200-BL
    = round(60.000 × 1.026.000 / 1.426.000)
    = 43.170

Phần cho PK-050
    = 60.000 - 43.170
    = 16.830
```

| Thành phần | Trước P10 | P10 | C60 phân bổ | Net sau giảm | Thuế 10% | Gồm thuế |
|---|---:|---:|---:|---:|---:|---:|
| CB-200-BL, 10 EA | 1.140.000 | 114.000 | 43.170 | 982.830 | 98.283 | 1.081.113 |
| PK-050, 5 EA | 400.000 | 0 | 16.830 | 383.170 | 38.317 | 421.487 |
| Phí STD | 30.000 | 0 | 0 | 30.000 | 3.000 | 33.000 |
| **Tổng** | **1.570.000** | **114.000** | **60.000** | **1.396.000** | **139.600** | **1.535.600** |

“Tổng trước P10” trong bảng đã gồm phí STD; cơ sở xét ngưỡng C60 chỉ gồm hàng sau P10. Không lấy tổng có phí để xét ngưỡng. Hai tổng này được đặt tên riêng để tránh dùng nhầm.

Giá trị 982.830 là giá trị cả dòng CB-200-BL sau mọi giảm. Không ép thành một đơn giá làm tròn rồi nhân 10 nếu thiết kế lưu giảm ở cấp dòng. Ví dụ, làm tròn một mức giá bình quân trước khi nhân có thể tạo chênh lệch không có trong phép phân bổ gốc.

### 12.3. Kết quả khả dụng và lịch giao

| Dòng nghiệp vụ | Lượng yêu cầu | Lượng xác nhận | Sẵn sàng | Xuất theo mô hình ca | Đến khách |
|---|---:|---:|---|---|---|
| CB-200-BL phần 1 | 10 EA tổng dòng | 8 EA | 11/01 10:00 | 12/01 | 13/01 |
| CB-200-BL phần 2 | — | 2 EA | 13/01 08:00 | 14/01 | 15/01 |
| PK-050 | 5 EA | 5 EA | 11/01 10:00 | 12/01 | 13/01 |

Kết luận chức năng:

- CB-200-BL được xác nhận đủ 10 EA về tổng lượng, nhưng chỉ 8 EA đáp ứng ngày khách yêu cầu.
- Ngày giao đủ của dòng CB-200-BL là 15/01/2027.
- PK-050 được xác nhận đủ 5 EA vào 13/01/2027.
- Nếu hỏi “cả đơn đã giao đủ theo lời hứa khi nào?”, ngày cuối trong ca là 15/01/2027.
- Lời hứa “giao toàn bộ đơn ngày 13/01” là sai với dữ kiện này.
- Chưa có bằng chứng hàng đã giao thực tế; đây là lịch xác nhận của đơn.

Không tự suy rằng bảng trên tạo ra đúng hai outbound delivery hoặc hai kiện. Việc gom/tách chứng từ giao hàng còn phụ thuộc tiêu chí và cấu hình logistics. Bài đang kiểm chứng lượng/ngày, chưa thực hiện outbound delivery.

### 12.4. Đối chiếu Commerce với SAP

Tên condition và trường hiển thị ở đích phải lấy từ mapping của dự án. Bảng sau nêu nội dung cần khớp, không áp đặt mã condition.

| Nội dung | Giá trị mong đợi của ca | Cách kiểm chứng |
|---|---:|---|
| SKU/material dòng A | CB-200-BL ↔ MAT-3101 | Mapping dòng nguồn–đích |
| Lượng/UoM dòng A | 10 EA | Dòng sales order |
| Giá cơ sở dòng A | 1.140.000 VND cho 10 EA | Giá, pricing unit, thành tiền |
| Giảm sản phẩm A | 114.000 VND | Điều kiện/giá trị giảm tương ứng |
| Giảm cấp giỏ phân bổ A | 43.170 VND | Kết quả mapping đã duyệt |
| Giảm cấp giỏ phân bổ B | 16.830 VND | Kết quả mapping đã duyệt |
| Tổng hàng net | 1.366.000 VND | Cộng các dòng sau giảm |
| Phí STD net | 30.000 VND | Điều kiện/phí được ánh xạ |
| Thuế | 139.600 VND | Tổng thuế dòng và phí |
| Tổng phải trả | 1.535.600 VND | Theo cùng phạm vi gồm thuế/phí |
| Xác nhận A | 8 EA ngày 13/01; 2 EA ngày 15/01 | Schedule line và loại ngày |
| Xác nhận B | 5 EA ngày 13/01 | Schedule line |
| Tham chiếu đơn | Một đơn nguồn liên kết đúng đơn đích | External reference/mapping |

Trong ca này, phải đối chiếu tổng số tiền và cả cấu phần theo hợp đồng. Nếu SAP lưu giảm bằng dấu âm còn kênh hiển thị số giảm dương, chuẩn hóa dấu khi so. Không cộng một khoản giảm âm rồi lại trừ trị tuyệt đối của nó.

### 12.5. Mẫu biên bản lần chạy

```text
Run ID: TM31-R01
Môi trường/build/cấu hình: [ghi thực tế]
Thời điểm và múi giờ: [ghi thực tế]
Khách / B2B unit / site / base store: [...]
Địa chỉ / phương thức giao / ngày yêu cầu: [...]
Catalog version / SKU / UoM: [...]
Cart ID / Commerce order ID / SAP sales order: [...]
Mã tương quan / thời điểm gửi và phản hồi: [...]

Giá và ưu đãi:
- Giá theo lượng: [...]
- Rule thực sự áp dụng: [...]
- Phân bổ giảm: [...]

Tiền:
- Hàng sau giảm: [...]
- Phí: [...]
- Thuế từng khoản và tổng: [...]
- Phải trả: [...]

Khả dụng và lịch:
- Nguồn kiểm tra, plant, thời điểm: [...]
- Lượng/ngày dự kiến trước đặt: [...]
- Lượng/ngày xác nhận sau tạo đơn: [...]

Đối chiếu:
- Trường sai đầu tiên: [...]
- Expected / Actual: [...]
- Bằng chứng nguồn / đích / kênh: [...]
- Kết luận: PASS / FAIL / BLOCKED
```

Nếu không có phản hồi SAP trong thời gian cam kết của môi trường, ghi rõ BLOCKED hay FAIL theo tiêu chí ca. Không điền mã đơn đích giả hoặc đánh dấu PASS chỉ vì thông điệp gửi đi đã thành công.

## 13. Các biến thể bắt buộc để tránh “đúng một giỏ hàng”

Mỗi biến thể dưới đây bắt đầu từ dữ liệu gốc TM-31. Các thay đổi không tự cộng dồn giữa các dòng.

### 13.1. Giảm lượng CB-200-BL xuống 9 EA

Bậc giá trở về 120.000 VND/EA:

```text
CB sau P10 = 9 × 120.000 × 90% = 972.000
Hàng sau P10 = 972.000 + 400.000 = 1.372.000
```

Giỏ dưới ngưỡng 1.400.000, nên C60 và FSHIP đều không thỏa. Phí STD vẫn 30.000. Tổng net là 1.402.000, thuế 140.200, phải trả **1.542.200 VND**.

Kết quả này cao hơn ca 10 EA 6.600 VND do mất bậc giá và ưu đãi. Không kết luận lỗi chỉ vì “mua ít mà tổng cao hơn”; cần kiểm tra chính sách thương mại và cách truyền đạt điều kiện.

### 13.2. Tăng lượng lên 11 EA

```text
CB sau P10 = 11 × 114.000 × 90% = 1.128.600
Hàng sau P10 = 1.528.600
Net sau C60 và cộng phí = 1.528.600 - 60.000 + 30.000
                       = 1.498.600
Thuế = 149.860
Phải trả = 1.648.460 VND
```

C60 chỉ giảm một lần. Khả dụng xác nhận CB-200-BL là 8 EA ngày 13/01 và 3 EA ngày 15/01 vì nguồn bổ sung có 4 EA. Không lặp giảm 60.000 cho từng phần giao.

### 13.3. Bỏ mã SAVE60 trong khi giữ 10 EA và 5 EA

C60 không thỏa điều kiện mã. FSHIP vẫn thỏa ngưỡng 1.426.000 và được chọn trong G-CART. Phí STD bằng 0. Tổng net 1.426.000, thuế 142.600, phải trả **1.568.600 VND**.

Biến thể này chứng minh engine phải chọn lại rule đủ điều kiện. Kết quả đúng không phải đơn giản xóa dòng giảm 60.000 rồi giữ mọi khoản khác nếu FSHIP được phép thay thế.

### 13.4. Giữ giỏ qua mốc C60 hết hiệu lực

Tại 17:59 ngày 11/01, ca chính còn thỏa C60. Tại 18:00, nếu giỏ chưa đặt đơn và sự kiện checkout gây tính lại theo hợp đồng ca, C60 hết hiệu lực. FSHIP vẫn đang có hiệu lực, nên tổng trở thành **1.568.600 VND** như biến thể bỏ mã.

Kênh phải cho khách thấy tổng đã đổi trước khi chấp nhận đặt hàng. Nếu đơn đã được chấp nhận trước mốc hết hạn, việc sau đó tái định giá hay giữ điều kiện phải theo quy tắc riêng; không tự áp kết quả của một giỏ chưa đặt lên một đơn đã xác nhận.

### 13.5. Đổi sang địa chỉ Z-B

Giữ nguyên hai sản phẩm, C60 và phí 30.000, chỉ đổi tax rate học tập từ 10% sang 5%. Vì ca làm tròn từng dòng:

| Khoản | Tax base | Thuế 5% trước làm tròn | Thuế sau làm tròn |
|---|---:|---:|---:|
| CB-200-BL | 982.830 | 49.141,5 | 49.142 |
| PK-050 | 383.170 | 19.158,5 | 19.159 |
| STD | 30.000 | 1.500 | 1.500 |
| **Tổng** | **1.396.000** | — | **69.801** |

Tổng phải trả là **1.465.801 VND**. Nếu tính thuế trên tổng net một lần sẽ được 69.800, chênh 1 VND. Ca này yêu cầu theo từng dòng nên 69.801 là oracle. Không đặt một tolerance tùy ý để che khác quy tắc làm tròn.

### 13.6. Đổi sang giao đủ một lần

Khách yêu cầu không tách giao. Trong biến thể này, chính sách ca là đồng bộ ngày đến của toàn bộ hàng theo ngày sớm nhất có thể giao đủ. Hàng CB-200-BL chỉ đủ từ nguồn bổ sung ngày 13/01, nên cả đơn được hứa đến **15/01/2027** theo lịch học tập.

Cần kiểm tra rằng lịch của PK-050 cũng được xử lý đúng theo chính sách đồng bộ này. Không giữ ngày 13/01 cho PK-050 trên giao diện rồi vẫn gọi là “giao đủ một lần”. Đây là giả định của biến thể; khi chạy hệ thống thực tế phải xác minh cơ chế delivery group/complete delivery đã được cấu hình tương ứng.

### 13.7. Hai đơn đồng thời, mỗi đơn mua 10 EA CB-200-BL

Bỏ PK-050 khỏi phân tích lượng của biến thể này để tập trung nguồn cung; không dùng tổng tiền của ca chính làm kết quả tiền cho đơn mới.

Giả sử đơn A lưu trước và nhận 8 EA ngày 13/01, 2 EA ngày 15/01. Nguồn của ca chỉ có 12 EA tổng cộng. Sau A còn 2 EA từ đợt bổ sung cho đơn B. Kỳ vọng của biến thể: B chỉ được xác nhận 2 EA ngày 15/01 và 8 EA chưa xác nhận, nếu không có cơ chế tạo nguồn cung khác.

Nếu B cũng được xác nhận 10 EA từ đúng 12 EA nguồn cung ban đầu, cần kiểm tra thứ tự tạo nhu cầu, vòng đời giữ lượng, scope of check và dữ liệu nguồn. Không kết luận trước rằng chỉ bộ đếm hiển thị của Commerce sai.

### 13.8. Nguồn bổ sung đến muộn vào thứ Sáu

Thay duy nhất mốc nguồn bổ sung của CB-200-BL thành thứ Sáu 15/01/2027 lúc 08:00. Theo lịch ca:

```text
Sẵn sàng: thứ Sáu 15/01
Xử lý +1 ngày làm việc: thứ Hai 18/01
Vận chuyển +1 ngày làm việc: thứ Ba 19/01
```

Phần 2 EA đến 19/01. Phần 8 EA sẵn sàng từ 11/01 vẫn đến 13/01 nếu cho phép tách giao. Không cộng hai ngày lịch rồi hứa Chủ nhật 17/01.

### 13.9. Backend trả giá khác sau khi tạo đơn

Giả sử SAP phản hồi tổng khác 1.535.600. Không tự thay tổng kênh bằng số mới và coi luồng đạt. Cần phân loại:

- Khác vì mất P10, mất C60 hoặc FSHIP áp dụng sai.
- Khác vì mapping phí hoặc thuế.
- Khác vì pricing date, khách hàng, UoM hoặc bậc giá.
- Khác vì backend tái định giá theo cấu hình ngoài hợp đồng ca.
- Khác chỉ ở biểu diễn hoặc cách làm tròn đã được quy định.

Ca chính yêu cầu tổng đã chấp nhận được bảo toàn theo mapping. Chênh thực sự là FAIL của ca; luồng ngoại lệ phải xử lý theo thiết kế, có thể cần xác nhận lại với khách trước khi tiếp tục. Không sửa thủ công condition chỉ để xóa dấu vết chênh lệch.

### 13.10. Gửi lại sau timeout đặt đơn

Timeout là trạng thái chưa biết kết quả, không tự chứng minh “chưa tạo đơn”. Bài yêu cầu thiết kế chống trùng bằng tham chiếu nghiệp vụ ổn định và quy tắc xử lý gửi lại đã được duyệt, không khẳng định mọi API SAP tự có cùng cơ chế idempotency.

Trong kiểm thử:

1. Ghi mã đơn nguồn/tham chiếu trước lần gửi đầu.
2. Gây tình huống phản hồi chưa về dù đích có thể đã lưu.
3. Thử gửi lại qua cơ chế của hệ thống.
4. Tra cứu chứng từ đích theo tham chiếu, không chỉ nhìn log của lần gửi lại.
5. Chứng minh kết quả cuối chỉ có một đơn nghiệp vụ và một bộ nhu cầu tương ứng.
6. Kiểm tra kênh nhận lại đúng mã đích, promotion không trừ hai lần và giữ lượng không bị nhân đôi.

Nếu thấy hai sales order, phải liên kết cả hai chứng từ trong báo lỗi. Không tự hủy một đơn ở môi trường dùng chung nếu chưa có quyền và phương án xử lý dữ liệu phù hợp.

## 14. Ma trận kiểm thử chức năng

Ma trận sau dùng để lập test case. Cột kết quả là nội dung phải chứng minh; mỗi dự án cần bổ sung dữ liệu và oracle cụ thể thay vì chỉ đánh dấu đã chạy.

| ID | Nội dung | Thao tác chính | Điều phải chứng minh |
|---|---|---|---|
| CAT-01 | Phiên bản catalog | Xem sản phẩm trước và sau đồng bộ được duyệt | Khách nhận đúng dữ liệu phiên bản đích |
| CAT-02 | Biến thể | Đổi màu/quy cách rồi thêm vào giỏ | SKU và material đích đúng lựa chọn |
| CAT-03 | Phạm vi khách | So hai B2B unit được định nghĩa | Quyền xem và mua đúng chính sách |
| CAT-04 | Tìm kiếm và PDP | Cùng SKU qua tìm kiếm và URL trực tiếp | Dữ liệu và quyền mua được kiểm chứng ở cả hai |
| PRI-01 | Bậc lượng | Thử 9, 10, 11 EA | Giá chuyển đúng ngưỡng, không cộng sai SKU |
| PRI-02 | Đơn vị giá | Thử giá theo 100 EA và bán theo BOX | Quy đổi và thành tiền đúng |
| PRI-03 | Khách hàng | Tính lại sau đăng nhập/đổi unit | Giá đúng khách hiện tại |
| PRI-04 | Hiệu lực giá | Chạy quanh ngày đổi giá | Dùng đúng ngày và khoảng hiệu lực |
| PRO-01 | Ngưỡng promotion | Qua ngưỡng theo cả hai hướng | Áp dụng và gỡ ưu đãi đúng |
| PRO-02 | Mã ưu đãi | Đúng, sai, xóa, hết hiệu lực | Điều kiện và thông báo phù hợp |
| PRO-03 | Cộng dồn | P10 + C60 + FSHIP | Chọn đúng tập rule, không giảm đôi |
| PRO-04 | Giới hạn thực thi | Tính lại giỏ nhiều lần | Không tích lũy giảm ngoài quy tắc |
| TAX-01 | Net/gross | Giỏ một dòng dễ tính | Không cộng thuế hai lần hoặc bỏ thuế |
| TAX-02 | Đổi địa chỉ | Chuyển Z-A sang Z-B trong ca | Tax base/rate/tổng được tính lại |
| TAX-03 | Làm tròn | Dùng dòng có phần lẻ thuế | Đúng chính sách từng dòng/theo tổng |
| TAX-04 | Phí | Đổi mode, thêm phí hoặc miễn phí | Phí và thuế phí cùng được cập nhật |
| AVL-01 | Nguồn khả dụng | So nhãn PLP với kiểm tra đủ lượng | Đúng ngữ nghĩa, nguồn, thời điểm |
| AVL-02 | Thiếu một phần | Yêu cầu 10 khi chỉ 8 đúng hạn | Hiển thị phần đúng hạn và phần muộn/chưa xác nhận |
| AVL-03 | Đồng thời | Hai phiên đặt cùng nguồn | Không xác nhận vượt chính sách nguồn cung |
| AVL-04 | Hủy/timeout | Hủy hoặc hết hạn giữ lượng | Nhu cầu/giữ chỗ được xử lý đúng vòng đời |
| DAT-01 | Lịch làm việc | Nguồn bổ sung sát cuối tuần | Không tính ngày nghỉ như ngày làm việc |
| DAT-02 | Loại ngày | So ngày API với nhãn giao diện | Không nhầm ship với arrival |
| DAT-03 | Chính sách giao | Chuyển giao từng phần/giao đủ | Lượng và ngày phản ánh đúng chính sách |
| ORD-01 | Tạo đơn | Đặt ca chính qua đủ các bước | Có chứng từ đích, đủ dòng và đúng cấu phần |
| ORD-02 | Phản hồi trễ | Giữ trạng thái chờ | Không báo xác nhận cuối trước bằng chứng |
| ORD-03 | Gửi lại | Timeout rồi retry có kiểm soát | Một đơn nghiệp vụ, không nhân nhu cầu/giảm giá |
| ORD-04 | Tái định giá | Cho backend trả khác hợp đồng | Phát hiện chênh và đi đúng luồng xử lý |
| ORD-05 | Lịch xác nhận đổi | Phản hồi cuối khác mô phỏng | Kênh cập nhật và thông báo theo chính sách |

Không gộp một lần chạy thành PASS cho mọi dòng chỉ vì đều đi qua cùng trang checkout. Chẳng hạn PRI-01 phải có dữ liệu quanh ngưỡng; AVL-03 phải có nhu cầu cạnh tranh thực sự; ORD-03 phải có tình huống chưa biết kết quả của lần gửi trước.

## 15. Bằng chứng và phân loại sai lệch

### 15.1. Bộ bằng chứng tối thiểu

| Điểm trong chuỗi | Bằng chứng | Giá trị cần liên kết |
|---|---|---|
| Catalog | Bản ghi đích và PDP khách | Catalog version, SKU, thuộc tính |
| PLP | Giá/nhãn hiển thị, thời điểm và điều kiện | SKU, giá cho lượng nào, nguồn chỉ mục nếu xác định được |
| Cart | Dòng hàng, giá, rule áp dụng, tổng | Cart ID, phiên bản/lần tính |
| Checkout | Địa chỉ, mode, phí, thuế, lịch | Bộ đầu vào cuối khách chấp nhận |
| Đơn thương mại | Snapshot hoặc dữ liệu đơn được lưu | Order ID, thời điểm chấp nhận |
| Tích hợp | Tham chiếu, dữ liệu nghiệp vụ gửi/nhận | Correlation ID và mapping nguồn–đích |
| SAP sales order | Dòng, điều kiện tiền, schedule line | Sales order, item, material, UoM |
| Kênh sau phản hồi | Chi tiết đơn và trạng thái cuối | Mã đích, tổng, lượng/ngày |

Ảnh chụp và log nên giới hạn dữ liệu cần thiết cho ca; che thông tin cá nhân hoặc thông tin bảo mật không liên quan khi chia sẻ. Dữ liệu học tập không cần chứa tên, địa chỉ thật.

### 15.2. Tìm điểm sai đầu tiên

Đi ngược từ kết quả sai đến điểm gần nhất vẫn đúng:

1. Nếu tổng SAP sai nhưng dữ liệu gửi đã sai, điều tra bước tính/đóng gói trước khi gửi.
2. Nếu dữ liệu gửi đúng mà điều kiện SAP sai, kiểm tra mapping, pricing procedure và tái định giá.
3. Nếu SAP đúng nhưng kênh hiển thị sai, kiểm tra phản hồi và biểu diễn.
4. Nếu catalog đích đã sai, không bắt đầu bằng sửa cart.
5. Nếu lịch SAP đúng nhưng kênh dùng ngày đầu tiên cho cả dòng, kiểm tra mapping lịch và cách hiển thị.
6. Nếu ngay kết quả mô phỏng đã khác oracle, xác nhận lại ngữ cảnh, dữ liệu nguồn và giả định của oracle.

“Điểm sai đầu tiên” giúp khoanh vùng, không tự động xác định người chịu lỗi. Có thể thiết kế hợp đồng chưa rõ, dữ liệu test không đạt điều kiện hoặc hệ thống có cấu hình khác với tài liệu ca.

### 15.3. Ma trận triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng phân biệt |
|---|---|---|
| PLP giá cũ, cart giá mới | Chỉ mục chậm hoặc khác cơ sở lượng | Nguồn giá và mốc cập nhật; giá lượng 1 so với lượng mua |
| P10 không xuất hiện | Sai SKU, khách, hiệu lực hoặc rule chưa công bố | Ngữ cảnh và kết quả rule |
| SAVE60 được chấp nhận nhưng không giảm | Không đủ ngưỡng, bị loại bởi quy tắc hoặc lỗi tính | Cơ sở ngưỡng, rule được chọn, discount thực tế |
| C60 và FSHIP cùng chạy | Sai group/độc quyền/thiết kế | Rule group, thứ tự và kết quả |
| Tổng đúng nhưng thuế sai | Một cấu phần khác đang bù chênh | Net, phí, giảm và thuế từng khoản |
| SAP mất đúng 60.000 giảm | Mapping hoặc tái định giá | Dữ liệu gửi, điều kiện nhận, pricing trace phù hợp |
| Nhãn còn hàng nhưng thiếu lượng | Nhãn tổng quát/snapshot khác phép kiểm tra chi tiết | Nguồn, timestamp, lượng và location |
| Đủ lượng nhưng trễ ngày | Lịch xử lý/vận chuyển hoặc nguồn tương lai | Sẵn sàng, ship, arrival, calendar |
| Đơn trùng sau retry | Tham chiếu hoặc cơ chế xử lý gửi lại chưa đúng | Hai chứng từ và cùng tham chiếu nguồn |
| Hủy đơn nhưng khả dụng không tăng như dự kiến | Chưa giải phóng, cập nhật chậm hoặc đang nhìn sai nguồn | Nhu cầu/giữ chỗ trước sau, thời điểm cập nhật |
| Địa chỉ đổi nhưng thuế giữ nguyên | Chưa tính lại hoặc dùng sai trường địa chỉ | Đầu vào quyết định thuế và kết quả mới |
| Toàn dòng hiện ngày sớm nhất | Bỏ phần giao muộn trong mapping/UI | Toàn bộ schedule line so với nội dung kênh |

### 15.4. Mẫu báo sai lệch chức năng

Một báo lỗi có thể viết:

> TM31-R01, KH-431/U-431, VND net, 11/01/2027 10:00 UTC+07:00. Đơn nguồn [mã] đã chấp nhận 10 EA CB-200-BL và 5 EA PK-050 với tổng 1.535.600 VND. SAP sales order [mã] có các cấu phần tiền đúng, xác nhận CB-200-BL 8 EA đến 13/01 và 2 EA đến 15/01. Trang chi tiết đơn hiển thị toàn bộ 10 EA đến 13/01. Kỳ vọng: thể hiện hai phần lượng/ngày hoặc cách biểu diễn tương đương đã duyệt. Actual: phần 2 EA đến 15/01 không được thể hiện. Đính kèm mapping dòng, schedule line và ảnh chi tiết đơn cùng thời điểm.

Báo lỗi này phân biệt tiền đúng và lịch sai, chỉ ra trường sai và có bằng chứng đủ để tái hiện. Câu “SAP giao trễ” không chính xác trong trường hợp này vì lịch SAP đã chứa ngày đúng.

### 15.5. Điều kiện kết thúc một ca

Đánh giá PASS khi:

- Dữ liệu và ngữ cảnh đáp ứng điều kiện đầu ca.
- Kết quả ở từng điểm kiểm chứng phù hợp oracle đã chốt.
- Các cấu phần và lượng/ngày liên kết được nguồn–đích.
- Trạng thái hiển thị phù hợp mức độ xác nhận.
- Không còn chênh lệch chưa giải thích trong phạm vi ca.

Đánh giá FAIL khi có sai lệch đã đủ dữ kiện chứng minh. Đánh giá BLOCKED khi thiếu dữ liệu, quyền xem, phản hồi hoặc quyết định nghiệp vụ khiến chưa thể kết luận. Không dùng PASS có ghi chú để che một điều kiện quan trọng chưa được kiểm chứng.

## 16. Phối hợp với dịch vụ khách hàng

Người hỗ trợ cần trả lời được ba câu hỏi từ cùng bộ dữ liệu:

1. **Khách đã chấp nhận số tiền nào?** Xem snapshot đơn và các điều kiện tại thời điểm chấp nhận, không chỉ giá hiện tại trên PDP.
2. **Hệ thống hiện xác nhận lượng/ngày nào?** Xem kết quả cuối và lịch từng phần, không chỉ nhãn tồn hiện tại.
3. **Có thay đổi nào cần khách chấp nhận lại?** Dựa vào quy tắc thay đổi giá/ngày của dự án và lịch sử thông báo.

Ví dụ TM-31: một tuần sau, giá CB-200-BL trên website tăng lên. Không lấy giá mới đó để giải thích lại tổng đơn đã chấp nhận trước đây. Tương tự, nếu hiện tại kho đã hết hàng, không suy rằng đơn cũ chưa được xác nhận; nhu cầu của đơn có thể đã được đáp ứng hoặc phân bổ trước.

Nếu khách đổi địa chỉ sau đặt, phải xem đồng thời tác động đến thuế, phí, plant/route, lịch và quyền thay đổi của chứng từ. Không xử lý như thay một dòng văn bản nếu nó là đầu vào xác định nghiệp vụ.

Lịch sử dịch vụ nên có mã đơn nguồn và đích, giá trị trước/sau, lý do thay đổi và thời điểm. Bài học này chỉ yêu cầu xác định bằng chứng và luồng xử lý; việc phát hành thông báo thật cho khách cần quyền và quy trình của tổ chức.

## 17. Bài tập tự thực hành

Các bài dùng dữ kiện TM-31, trừ bài nêu tình huống riêng. Mỗi bài độc lập. Hãy ghi phép tính hoặc bằng chứng cần có trước khi xem phần tự đối chiếu.

1. **Chọn nguồn chuẩn.** Lập bảng sáu thành phần: catalog, giá, khuyến mại, thuế, khả dụng, ngày giao. Trong ca TM-31, nguồn nào quyết định từng thành phần và bằng chứng nào được dùng sau tạo đơn?

2. **Giá danh sách khác giỏ hàng.** PLP hiển thị CB-200-BL 120.000 VND còn cart 10 EA dùng 114.000 VND trước P10. Có đủ căn cứ báo lỗi không? Cần kiểm tra trường nào?

3. **Sai biến thể.** PDP hiển thị màu xanh nhưng dòng SAP là material của màu đỏ; tổng tiền vẫn bằng ca chính. Xác định kết luận và bộ bằng chứng tối thiểu.

4. **Tính lại ca chính.** Tính giá trị hàng trước P10, sau P10, sau C60, tổng net gồm phí, thuế và phải trả.

5. **Phân bổ C60.** Tính phần giảm cho mỗi dòng và giá trị net của hai dòng sau mọi giảm. Nêu bất biến phải thỏa.

6. **Lượng 9 EA.** Giữ PK-050 5 EA, đổi CB-200-BL thành 9 EA. Rule nào chạy? Tổng thanh toán bao nhiêu?

7. **Lượng 11 EA.** Tính tổng tiền và lịch xác nhận CB-200-BL khi tăng lên 11 EA.

8. **Xóa SAVE60.** Giữ lượng ca chính, xóa mã. FSHIP vẫn có hiệu lực. Tổng tiền phải đổi thế nào?

9. **Hết hiệu lực.** Giỏ được tính lúc 17:59 và chưa đặt đơn. Đến 18:00, checkout tính lại. Kết quả C60, FSHIP và tổng phải trả là gì?

10. **Đổi địa chỉ.** Giữ dữ kiện ca chính nhưng chuyển sang Z-B, dùng làm tròn từng dòng. Tính tổng thuế và phải trả. Vì sao khác phép nhân tổng net với 5%?

11. **Đơn vị giá riêng.** Một SKU khác có giá 250.000 VND/100 EA. Kênh bán 2 BOX, 1 BOX = 10 EA. Không có giảm/thuế/phí trong bài nhỏ này. Thành tiền là bao nhiêu? Hai lỗi mapping nào cần tránh?

12. **Nhầm gross.** Trong bài nhỏ độc lập, một mặt hàng có giá gross 110.000 VND với thuế duy nhất 10%, không có giảm/phí. Net và thuế đã nằm trong giá là bao nhiêu? Nếu lại cộng thêm 11.000 sẽ sai ở đâu?

13. **Nhầm tồn với khả dụng.** Kho có 12 EA CB-200-BL, 4 EA đã thuộc nhu cầu khác. Một người đề nghị xác nhận 10 EA đến 13/01 chỉ vì tồn 12. Phản biện bằng dữ kiện của ca.

14. **Đọc lịch từng phần.** Với ca chính, tỷ lệ lượng CB-200-BL đáp ứng ngày yêu cầu là bao nhiêu? Ngày giao đủ của dòng là ngày nào? Có thể nói “đủ 10 EA đúng ngày yêu cầu” không?

15. **Giao đủ một lần.** Áp dụng chính sách đồng bộ toàn đơn của biến thể giao đủ. Ngày đến cho cả đơn là gì và vì sao cần kiểm tra cả PK-050?

16. **Cuối tuần.** Nguồn bổ sung chuyển thành 15/01/2027 08:00. Tính ngày đến của 2 EA muộn theo lịch ca.

17. **Đồng thời.** A lưu đơn 10 EA trước; B sau đó cũng mua 10 EA. Chỉ có 12 EA tổng nguồn và không được tạo thêm nguồn. Lượng nào còn cho B? Bằng chứng nào xác định có xác nhận vượt nguồn?

18. **Làm tròn riêng.** Một ca nhỏ có 3 dòng, mỗi dòng net 105 VND, thuế học tập 10%, làm tròn số 0,5 lên đơn vị gần nhất. So tổng thuế khi làm tròn từng dòng và khi làm tròn trên tổng.

19. **Timeout và gửi lại.** Storefront hết thời gian chờ, SAP đã có một sales order nhưng phản hồi chưa về. Cần làm gì để kiểm chứng gửi lại không tạo đơn và nhu cầu trùng?

20. **Viết báo lỗi.** Tiền Commerce và SAP cùng đúng 1.535.600; SAP xác nhận 8 EA ngày 13/01 và 2 EA ngày 15/01, nhưng chi tiết đơn thương mại báo 10 EA ngày 13/01. Viết một báo lỗi ngắn có expected, actual và bằng chứng.

## 18. Hướng tự đối chiếu

### Bài 1

Catalog cần kiểm chứng ở phiên bản Online và giao diện khách. Giá, P10/C60/FSHIP, thuế và phí do Commerce quyết định trong hợp đồng TM-31. Khả dụng và lịch giao lấy từ S/4HANA. Sau tạo đơn, đối chiếu sales order và phản hồi về kênh để xác định kết quả tiền và xác nhận cuối phù hợp hợp đồng; không đổi sang kiến trúc synchronous pricing giữa chừng.

### Bài 2

Chưa đủ căn cứ báo lỗi. PLP đang hiển thị giá cho lượng 1, còn cart 10 EA đạt bậc 114.000. Kiểm tra SKU, cơ sở lượng, chú thích thang giá, net/gross, khách, thời điểm và nguồn giá. Nếu mọi cơ sở phải giống nhau theo thiết kế mà vẫn khác thì mới xác định sai lệch.

### Bài 3

FAIL về danh tính hàng hóa. Cần SKU chọn ở PDP/cart, thuộc tính màu, mapping SKU–material và material/UoM trong dòng SAP. Tổng tiền đúng không làm ca đạt vì có thể giao sai sản phẩm.

### Bài 4

Giá trị hàng trước P10: 1.540.000. Sau P10: 1.426.000. Sau C60: 1.366.000. Cộng phí net 30.000 thành 1.396.000. Thuế 139.600; phải trả **1.535.600 VND**. Không đưa phí vào cơ sở ngưỡng C60.

### Bài 5

C60 phân bổ 43.170 cho CB-200-BL và 16.830 cho PK-050. Net sau giảm lần lượt 982.830 và 383.170. Tổng phân bổ bằng 60.000; tổng net hai dòng bằng 1.366.000. Cộng thêm phí 30.000 mới ra tổng net chịu thuế của đơn.

### Bài 6

CB-200-BL dùng 120.000/EA, sau P10 là 972.000. Cộng PK-050 thành 1.372.000, dưới ngưỡng nên C60 và FSHIP không chạy. Phí STD 30.000, net 1.402.000, thuế 140.200, phải trả **1.542.200 VND**.

### Bài 7

Hàng sau P10 là 1.528.600; C60 chạy một lần. Net gồm phí 1.498.600, thuế 149.860, phải trả **1.648.460 VND**. CB-200-BL được xác nhận 8 EA đến 13/01 và 3 EA đến 15/01.

### Bài 8

C60 không thỏa mã; FSHIP được chọn và phí về 0. Net 1.426.000, thuế 142.600, phải trả **1.568.600 VND**. Không chỉ cộng lại 60.000 vào tổng cũ vì phí cũng thay đổi.

### Bài 9

Tại 18:00, C60 hết hiệu lực theo quy tắc ca; FSHIP vẫn đủ điều kiện. Tổng **1.568.600 VND**. Khách cần thấy tổng mới trước khi xác nhận đặt đơn. Kết quả này áp dụng cho giỏ chưa đặt, không tự quyết định cách xử lý đơn đã được chấp nhận trước đó.

### Bài 10

Thuế từng khoản: 49.142, 19.159 và 1.500, tổng **69.801 VND**. Phải trả **1.465.801 VND**. Tính một lần 1.396.000 × 5% cho 69.800; chênh 1 VND do làm tròn từng dòng. Oracle phải theo chính sách đã chốt, không dùng cả hai kết quả như tương đương.

### Bài 11

2 BOX = 20 EA; thành tiền 20 × 250.000 / 100 = **50.000 VND**. Tránh truyền 2 với đơn vị EA và tránh coi giá 250.000 là giá cho 1 EA. Phải đối chiếu cả quy đổi đơn vị và pricing unit.

### Bài 12

Net = 110.000 / 1,10 = **100.000**; thuế đã gồm = **10.000 VND**. Cộng thêm 11.000 là tính thêm thuế trên một giá đã gồm thuế và đồng thời lấy sai cơ sở net. Tổng đúng vẫn 110.000 trong dữ kiện bài nhỏ.

### Bài 13

Chỉ 8 EA khả dụng từ 11/01, đáp ứng đến 13/01 theo lịch. Hai EA còn thiếu phải lấy từ nguồn bổ sung 13/01 và đến 15/01. Tồn vật lý 12 gồm 4 EA thuộc nhu cầu khác; không được sử dụng lại để hứa cùng nguồn cho đơn mới.

### Bài 14

8/10 = **80%** lượng dòng CB-200-BL đáp ứng ngày yêu cầu. Ngày giao đủ là **15/01/2027**. Có đủ 10 EA được xác nhận về tổng lượng, nhưng không đủ 10 EA vào 13/01.

### Bài 15

Theo chính sách biến thể, cả đơn đến **15/01/2027**. PK-050 phải đồng bộ lịch với phần CB-200-BL đến muộn; nếu vẫn giao 13/01 thì không còn đáp ứng yêu cầu giao đủ một lần của biến thể.

### Bài 16

Nguồn sẵn sàng thứ Sáu 15/01; thêm 1 ngày xử lý sang thứ Hai 18/01, thêm 1 ngày vận chuyển sang thứ Ba **19/01/2027**. Thứ Bảy và Chủ nhật không được tính là ngày làm việc.

### Bài 17

A dùng 8 EA nguồn hiện tại và 2 EA nguồn bổ sung. B còn **2 EA đến 15/01**, phần 8 EA chưa xác nhận theo dữ kiện giới hạn của ca. Xem cả hai sales order, lượng/ngày xác nhận, nhu cầu, giữ lượng và tổng nguồn tại thời điểm liên quan. Không dùng hai ảnh PLP “còn hàng” để kết luận không vượt nguồn.

### Bài 18

Mỗi dòng có thuế 10,5, làm tròn thành 11; tổng từng dòng là **33 VND**. Tổng net 315, thuế trên tổng 31,5 làm tròn thành **32 VND**. Chênh 1 VND do cấp làm tròn. Ca thực tế phải chọn cách đã được quy định.

### Bài 19

Giữ tham chiếu nghiệp vụ ổn định, tra cứu chứng từ đích và chạy đúng cơ chế gửi lại đã thiết kế. Kiểm tra cuối cùng có một đơn nghiệp vụ, một bộ nhu cầu/giữ lượng phù hợp và một mapping mã đích. Timeout chỉ nói chưa nhận được kết quả trong khoảng chờ.

### Bài 20

Có thể viết: “TM31-R01, dòng CB-200-BL 10 EA. Expected: 8 EA nhận 13/01 và 2 EA nhận 15/01 theo schedule line SAP và chính sách hiển thị từng phần. Actual: chi tiết đơn kênh thương mại hiển thị cả 10 EA nhận 13/01. Tổng tiền hai hệ thống đều 1.535.600. Bằng chứng: mã đơn nguồn/đích, mapping dòng, schedule line và ảnh giao diện cùng thời điểm.” Phạm vi lỗi là chuyển/hiển thị lời hứa giao, chưa có bằng chứng lỗi tính tiền hay giao hàng thực tế.

## 19. Tài liệu SAP để tra cứu theo đúng phạm vi

Các tài liệu sau hỗ trợ những nhánh đã phân biệt trong bài. Khi áp dụng, chọn phiên bản phù hợp môi trường; không trộn chức năng của các gói hoặc phiên bản thành một kiến trúc giả định.

| Tài liệu | Mục đích tra cứu |
|---|---|
| [Synchronizing Catalogs](https://help.sap.com/docs/SAP_COMMERCE/d0224eca81e249cb821f2cdf45a82ace/8c6a38118669101481bdf1303d70949e.html?locale=en-US) | Catalog version và quan hệ đồng bộ |
| [Synchronizing Items](https://help.sap.com/docs/SAP_COMMERCE/d0224eca81e249cb821f2cdf45a82ace/e5a1d69811184111b76352e836207f31.html) | Thao tác đồng bộ một tập item trong Backoffice |
| [Base Store Management](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/4f55aad5e42f4ff68d24e803adfd259c.html) | Thiết lập cửa hàng và cách hiển thị net/gross |
| [Importing Products and Orders](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/aa417173fe4a4ba5a473c93eb730a417/8bdf595b86691014b902e0974f71491a.html) | Ví dụ PriceRow, thang lượng và giá biến thể |
| [Time-Dependent Prices and Discounts](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/aa417173fe4a4ba5a473c93eb730a417/15eebf2f6e02447dbcefb35096dfadc5.html) | Hiệu lực theo ngày của dữ liệu giá/giảm/thuế |
| [Promotion Rule Groups](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/19de896a9aa64864a094bf7c5eb56068.html) | Quan hệ rule group, độc quyền và ưu tiên |
| [Viewing Promotions Applied to a Cart](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/e1391e5265574bfbb56ca4c0573ba1dc/68efa849eef143898e129af08f32cbac.html) | Bằng chứng ưu đãi đã thực sự áp dụng |
| [Mapping Price and Cost Values](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/8ce6157b995e418093b6e5410bcd74b2/da46f91e7f9f49a098f1e45dd3c9da80.html?locale=en-US&state=PRODUCTION&version=latest) | Nhánh Commerce pricing với order management bất đồng bộ |
| [Synchronous Pricing](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/47ad58c1a27447949aad8addbee46fca/25ed7c0fd8904a38b3bb2001d0de96e1.html?locale=en-US&state=PRODUCTION&version=2211) | Nhánh giá trực tiếp từ S/4HANA và giới hạn cần chú ý |
| [Stock Management](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/7e47d40a176d48ba914b50957d003804/8aef948986691014bd5bbb9f2ecfb33f.html) | Trạng thái tồn và nguồn kho trong Commerce |
| [About Stock Service](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/7e47d40a176d48ba914b50957d003804/8c63e4ad8669101480079df9ecbfcc6f.html?locale=en-US&state=PRODUCTION&version=v2211) | Khả năng reserve/release để đối chiếu với thiết kế thực tế |
| [Product Availability Check (CA-ATP-PAC)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/86990a56d448792de10000000a44538d.html) | Phạm vi kiểm tra, xác nhận lượng/ngày và scheduling |

Khi làm việc, giữ bộ phiếu ngữ cảnh, bảng tiền từng cấu phần và bảng lượng/ngày cạnh nhau. Chỉ khi ba bảng này cùng liên kết được tới đơn nguồn và chứng từ SAP, kết quả kiểm chứng mới đủ rõ để sử dụng trong xử lý nghiệp vụ và hỗ trợ khách hàng.
