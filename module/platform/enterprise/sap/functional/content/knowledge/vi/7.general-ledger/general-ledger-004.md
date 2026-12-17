# Posting key, field status và các điều kiện kiểm soát nhập liệu

Một dòng chứng từ FI không chỉ cần có tài khoản và số tiền. Hệ thống còn phải biết dòng đó là Nợ hay Có, thuộc loại tài khoản nào, trường nào được nhập và dữ liệu có hợp lệ cho nghiệp vụ hay không. Posting key cùng field status là hai lớp quan trọng trong cơ chế kiểm soát này.

Với SAP Functional, mục tiêu không phải làm mọi trường đều xuất hiện hoặc đổi mọi trường thành bắt buộc. Mục tiêu là thu thập đúng dữ liệu cho giao dịch, giữ được luồng tích hợp và giải thích được nguyên nhân khi hệ thống chặn hạch toán.

Bài học phân biệt posting key, field status group, field status variant và các kiểm tra bổ sung. Các bước IMG được đặt trong phạm vi ECC hoặc S/4HANA on-premise/Private Edition có hỗ trợ; Public Edition được phân biệt riêng. Ví dụ cùng số tài khoản chỉ phục vụ học tập, không phải quy tắc kế toán pháp định hoặc mô tả một lần triển khai thực tế.

## 1. Nhìn việc nhập chứng từ theo nhiều lớp kiểm soát

Khi một trường bị ẩn hoặc hệ thống yêu cầu thêm dữ liệu, chưa nên kết luận ngay “field status sai”. Cần xác định lớp đang tác động.

| Lớp | Câu hỏi kiểm soát | Ví dụ |
|---|---|---|
| Loại chứng từ | Giao dịch này được dùng những loại tài khoản nào? | Loại chứng từ cho phép G/L nhưng không cho phép customer |
| Posting key | Dòng thuộc account type nào, Nợ hay Có? | 40 cho dòng Nợ G/L thông thường |
| G/L và field status | Dòng vào tài khoản này cần/được nhập trường nào? | Dòng chi phí yêu cầu một cost center |
| Master data | Đối tượng có tồn tại, có hiệu lực và dùng được không? | Cost center hết hiệu lực ở ngày hạch toán |
| Quy tắc nghiệp vụ | Giá trị nhập có phù hợp tình huống không? | Loại tài khoản cần một đối tượng CO thực |
| Nguồn giao dịch/app | Nguồn có cung cấp trường và giá trị không? | PO đưa cost center sang chứng từ FI |
| Validation/derivation | Có kiểm tra hoặc suy dẫn bổ sung nào đang áp dụng? | Quy tắc kiểm tra tổ hợp tài khoản–đơn vị |
| Điều kiện hạch toán | Kỳ, quyền, tiền tệ, số dư và điều kiện khác có cho phép? | Kỳ FI đang đóng |

Một trường hiển thị Optional không bảo đảm có thể post để trống trong mọi trường hợp. Một trường được nhập đủ cũng chưa bảo đảm giá trị đó hợp lệ. Một app không hiển thị posting key không có nghĩa hệ thống không sử dụng thông tin này.

Chuỗi phân tích nên bắt đầu từ dòng lỗi và thông báo cụ thể, sau đó kiểm tra đúng account, company code, posting key, field status cùng các điều kiện liên quan.

## 2. Posting key kiểm soát gì?

Posting key là khóa số hai ký tự điều khiển dòng chứng từ cùng với tài khoản. Những thuộc tính chính gồm account type, chỉ báo Nợ/Có và bố cục nhập liệu. Trong mô hình FI cổ điển, posting key được định nghĩa ở cấp client và có thể tác động nhiều company code. Tham khảo [SAP Help: Posting Key](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/12f6c353fad0b44ce10000000a174cb4.html).

Một số posting key chuẩn thường gặp:

| Posting key | Loại dòng thông thường | Hướng hạch toán |
|---|---|---|
| 40 | G/L account | Nợ |
| 50 | G/L account | Có |
| 01 | Customer invoice | Nợ customer |
| 11 | Customer credit memo | Có customer |
| 31 | Supplier/vendor invoice | Có supplier |
| 21 | Supplier/vendor credit memo | Nợ supplier |

Bảng chỉ nêu các trường hợp quen thuộc. SAP có posting key khác cho thanh toán, special G/L, tài sản và các luồng tích hợp. Không phát biểu rằng mọi dòng G/L trong mọi nguồn đều chỉ có 40/50.

Posting key không tự chọn tài khoản chi phí, doanh thu hoặc tồn kho. Nó xác định loại dòng và cách xử lý; tài khoản cụ thể do người dùng nhập hoặc do quy tắc xác định tài khoản của nghiệp vụ cung cấp.

Ví dụ, 40 có thể được dùng cho dòng Nợ một tài khoản chi phí hoặc một tài khoản tài sản phù hợp với loại giao dịch. Không nên học “40 luôn là chi phí” hoặc “50 luôn là doanh thu”.

### Posting key phải khớp với loại chứng từ và tài khoản

Loại chứng từ giới hạn các account type được phép; posting key xác định account type của từng dòng. Nếu hai phần không tương thích, giao dịch không thể được coi là hợp lệ chỉ vì tổng Nợ bằng tổng Có.

Một số trường hợp cần phân biệt:

- Chọn key của supplier nhưng nhập một G/L account không biến G/L đó thành supplier.
- Dùng key G/L không cho phép post trực tiếp vào reconciliation account như một tài khoản thường.
- Special G/L indicator và loại giao dịch có các điều kiện riêng; không thay chúng chỉ bằng cách đảo Nợ/Có.
- Đảo chứng từ không đơn giản là đổi key trong dữ liệu của chứng từ đã post.

### Không phải lúc nào người dùng cũng nhập posting key

Nhiều app Fiori yêu cầu người dùng chọn Debit/Credit hoặc nhập vào cột Nợ/Có; hệ thống xác định posting key phía sau. SAP mô tả cách làm này tại [Explaining Document Types, Document Numbering and Posting Keys](https://learning.sap.com/courses/explaining-general-concepts-of-postings/explaining-the-usage-of-document-types-document-numbering-and-posting-keys_ed03c058-01fa-4b33-b5c3-b79348d3cbdd).

Do đó, hướng dẫn thao tác phải theo app thực tế. Không bắt người dùng tìm ô posting key trên một app không cung cấp ô đó. Khi chẩn đoán, vẫn cần nhận diện dòng Nợ/Có, account type và posting key thực sự được hệ thống sử dụng nếu có thể xem bằng công cụ được hỗ trợ.

## 3. Field status group và field status variant liên kết như thế nào?

Field status group là nhóm thiết lập trạng thái của các trường khi nhập dòng chứng từ cho một G/L account. Các group nằm trong một field status variant; variant được gán cho company code. G/L account giữ mã group ở dữ liệu company code tương ứng.

Chuỗi tra cứu:

    Company code
        → field status variant được gán
        → field status group của G/L account tại company code
        → trạng thái từng trường/nhóm trường
        + field status của posting key
        → trạng thái nhập liệu cần đánh giá
        + các điều kiện ứng dụng/nghiệp vụ khác

Ví dụ, V100 dùng variant ZFS1; account 642100 tại V100 dùng group ZEXP. Khi hạch toán vào 642100, hệ thống cần cấu hình ZEXP thuộc đúng ZFS1. Nhìn thấy group ZEXP trong một variant khác không chứng minh V100 đang sử dụng cấu hình đó.

Một variant có thể được nhiều company code dùng chung. Một group có thể được nhiều G/L account tham chiếu. Sửa một group đang dùng chung vì một tài khoản có thể làm thay đổi cách nhập của nhiều tài khoản và quy trình khác.

SAP giải thích quan hệ variant–group–company code cùng việc gán group cho G/L tại [Creating Field Status Groups](https://learning.sap.com/courses/detailing-configuration-of-r2r-posting-processes/creating-field-status-groups_caf6beb5-0e74-4bff-93cd-5ffcc0658289).

Không nhầm field status variant với fiscal year variant, posting period variant hoặc Financial Statement Version. Những cấu hình đó có mục tiêu khác nhau. Khi tài liệu dùng chữ viết tắt “FSV”, cần ghi đầy đủ đang nói field status variant hay financial statement version.

| Đối tượng | Gán/tham chiếu chính | Mục đích |
|---|---|---|
| Field status variant | Gán cho company code | Tập hợp các field status group sử dụng |
| Field status group | Tham chiếu ở G/L company code data | Kiểm soát trường dòng chứng từ của account |
| Posting key field status | Theo posting key | Kiểm soát trường theo loại dòng/giao dịch |
| G/L account group | Cấp master data của account | Kiểm soát tạo master, dải số và các trường master |
| FSV báo cáo | Gán tài khoản vào cấu trúc báo cáo | Trình bày số dư, không điều khiển nhập dòng FI |

## 4. Ba trạng thái nhập liệu và quy tắc kết hợp

Trong cơ chế field status dòng chứng từ đang xét, các trạng thái chính là:

- **Suppress/Hide:** không cho nhập trường trên màn hình tương ứng.
- **Required Entry:** trường phải có giá trị theo yêu cầu kiểm tra.
- **Optional Entry:** cho phép nhập, không bắt buộc chỉ từ thiết lập này.

“Required” không nhất thiết có nghĩa người dùng phải tự gõ tay nếu một luồng được hỗ trợ cung cấp giá trị hợp lệ. Cần kiểm tra giá trị cuối được hệ thống kiểm tra, nguồn suy dẫn và thời điểm của quy trình.

Quy tắc ghép field status của account với posting key:

| Account/group | Posting key Optional | Posting key Required | Posting key Suppress |
|---|---|---|---|
| Optional | Optional | Required | Suppress |
| Required | Required | Required | Xung đột |
| Suppress | Suppress | Xung đột | Suppress |

Optional không ghi đè Required hoặc Suppress. Đặc biệt, Required gặp Suppress là cấu hình không nhất quán, không phải “Suppress thắng và bỏ qua điều kiện bắt buộc”. SAP mô tả quy tắc cùng tình huống xung đột tại [SAP Help: Linking Field Status Definitions](https://help.sap.com/docs/PRODUCT_ID/a8aaa72cb39a48528b39b61623c15baa/ef4ad953189a424de10000000a174cb4.html).

Một ví dụ: account yêu cầu Cost Center nhưng posting key suppress Cost Center. Đổi giá trị nhập hoặc gõ một mã vào trường khác không giải quyết được xung đột. Phải xác định thiết kế đúng rồi điều chỉnh đúng nguồn field status trong phạm vi được hỗ trợ.

Không áp máy móc một bảng ưu tiên gồm “Display” vào mọi trường hợp. Field status khi tạo/sửa master data có thể có các lựa chọn và quy tắc khác. Trong bài, bảng trên chỉ mô tả ba trạng thái nhập dòng chứng từ và cách ghép đang xét.

Cũng không kết luận “Suppress nghĩa là chứng từ không thể chứa dữ liệu kỹ thuật đó”. Bố cục nhập trực tiếp, giá trị hệ thống suy dẫn và cấu trúc lưu của các luồng có thể khác nhau. Khi cần đánh giá dữ liệu thực sự ghi nhận, xem chứng từ cùng công cụ báo cáo phù hợp.

## 5. Phân biệt field status của master data và của chứng từ

Hai câu hỏi thường bị trộn:

1. Khi tạo G/L account, field nào được nhập trong master data?
2. Khi post vào G/L account, field nào được nhập trên dòng chứng từ?

Account group và điều khiển giao dịch master data liên quan câu hỏi thứ nhất. Field status group của G/L cùng posting key liên quan câu hỏi thứ hai. Một thay đổi ở account group không tự thay quy tắc nhập cost center trên mọi chứng từ.

| Hiện tượng | Nơi cần xem trước |
|---|---|
| Không thấy field khi tạo G/L master | Account group, giao dịch/app master và quyền |
| Không thấy field trên dòng journal entry | Posting key, G/L FSG, app và điều kiện giao dịch |
| Field xuất hiện nhưng giá trị bị từ chối | Master data, hiệu lực, phạm vi và kiểm tra nghiệp vụ |
| Chỉ một app không hiện field | Khả năng app, personalization/extension và field control |
| Chứng từ đã post không cho đổi một field | Quy tắc thay đổi chứng từ và giới hạn đối tượng |

SAP phân biệt account group, posting key và field status group tại [Field Status — Account Group vs Posting Key vs Field Status Group](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878778.html).

Ví dụ, làm Field Status Group thành trường bắt buộc khi tạo G/L master không có nghĩa Cost Center đã thành bắt buộc khi post. Cần gán một group có thiết lập Cost Center phù hợp và kiểm tra group đó thuộc variant của company code.

Ngược lại, sửa field status chứng từ để một field hiển thị không nhất thiết giải quyết lỗi master data chưa được mở rộng tại company code. Nếu account chưa dùng được, xử lý điều kiện dữ liệu trước khi đánh giá bố cục.

## 6. Các điều kiện kiểm soát bổ sung

### 6.1. Thuộc tính G/L account

Account type, tax category, account currency, reconciliation indicator, chỉ báo automatic posting, block và các thuộc tính khác có thể giới hạn cách dùng tài khoản.

Một field tax được đặt Optional chưa bảo đảm nhập được mọi tax code. Một account không liên quan thuế hoặc một tax code không hợp lệ theo dữ liệu tổ chức vẫn có thể bị kiểm tra. Tương tự, đủ field status không làm một reconciliation account trở thành account manual posting.

### 6.2. FI–CO và tính hợp lệ của đối tượng

Tài khoản có liên quan CO có thể cần một đối tượng hạch toán quản trị hợp lệ. Trường Cost Center Optional chỉ có nghĩa field status không bắt buộc riêng cost center; nghiệp vụ vẫn có thể cần cost center, order, WBS hoặc đối tượng phù hợp khác.

Không đặt Cost Center Required cho mọi account chi phí nếu một số luồng hợp lệ phải ghi vào internal order hoặc WBS. Khi đó, cần phân nhóm account/kiểm soát phù hợp hoặc rule theo điều kiện, thay vì ép mọi quy trình phải có cùng một loại đối tượng.

Nếu người dùng nhập cost center nhưng vẫn lỗi CO, kiểm tra hiệu lực, company code, trạng thái, loại account/cost element và các logic suy dẫn/thay thế. SAP có ví dụ KI235 vẫn xảy ra sau nhập account assignment do điều kiện account hoặc substitution tại [SAP KBA 3597750](https://userapps.support.sap.com/sap/support/knowledge/en/3597750).

### 6.3. Validation và substitution

Validation kiểm tra điều kiện và giá trị; substitution có thể suy dẫn hoặc thay giá trị theo chức năng được hỗ trợ. Chúng không đồng nghĩa field status, và không nên được thêm chỉ để che một mâu thuẫn Suppress–Required.

Public Edition và các release S/4HANA có app Manage Substitution/Validation Rules với business context/event cùng phạm vi trường xác định. Phải chọn đúng context và kiểm tra khả năng trước khi thiết kế rule. Tham khảo [SAP Help: Manage Substitution/Validation Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/90c07e91c7a64f328be3fd6b48955b13/5c8c2825535f4e3aa9b7f716a0085221.html?locale=en-US).

Ví dụ, yêu cầu “chỉ account thuộc nhóm X và company code V100 phải có mã dự án” có thể là kiểm tra theo điều kiện. Một FSG dùng chung quá rộng có thể không phản ánh đúng phạm vi. Cần đánh giá phương án được hỗ trợ và kiểm thử cả nhánh áp dụng lẫn không áp dụng.

Không giả định mọi app rule có thể đọc tùy ý cả chứng từ hoặc sửa mọi field. Context, event, trường được phép và thứ tự xử lý phụ thuộc chức năng/release.

### 6.4. Header, document splitting, kỳ và quyền

Một số yêu cầu ở header như Reference hoặc Header Text có thể được điều khiển qua thiết lập document type hoặc chức năng riêng; không tìm mọi field header trong FSG dòng.

Document splitting và quy tắc báo cáo có thể tạo yêu cầu với profit center/segment theo thiết kế. Kỳ đóng, quyền hạch toán, document type, number range hoặc chứng từ không cân bằng cũng có thể ngăn post dù mọi field bắt buộc đã được nhập.

Không tạo một thứ tự chạy kiểm tra cố định cho mọi app; điều cần làm là đọc đúng thông báo và khoanh lớp nguyên nhân. Một lỗi được phát hiện trước có thể che lỗi tiếp theo cho tới khi dữ liệu được sửa.

## 7. Cấu hình có kiểm soát trên môi trường IMG

Các điểm truy cập thường dùng trên ECC/S/4HANA on-premise hoặc Private Edition gồm:

| Nội dung | Điểm truy cập điển hình |
|---|---|
| Posting key | Define Posting Keys, thường qua OB41 |
| Variant và group | Define Field Status Variants, thường qua OBC4 |
| Assignment variant | Assign Company Code to Field Status Variants, thường qua OBC5 |
| Group của G/L tại company code | G/L master, chẳng hạn FS00 ở hệ hỗ trợ |
| Kiểm tra global parameters | Màn hình company code tương ứng theo release |

Đường dẫn cây IMG có thể khác theo phiên bản. Xác nhận tên activity, object và help trước khi thay đổi. SAP hướng dẫn truy vết qua posting key, G/L cùng company code tại [Field Status Configuration](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878346.html).

Quy trình triển khai:

1. Mô tả yêu cầu theo account, company code, field và loại giao dịch.
2. Liệt kê các account/company code đang dùng cùng group/variant.
3. Đọc baseline ở G/L FSG và posting key.
4. Xác nhận các nguồn giao dịch manual, MM, SD, PP hoặc interface bị ảnh hưởng.
5. Tạo/copy group riêng khi thiết kế cần tách phạm vi, bằng chức năng được hỗ trợ.
6. Duy trì trạng thái đúng cho các field cần thay đổi; giữ nguyên ngoài phạm vi.
7. Gán group vào đúng G/L company code data; kiểm tra variant assignment.
8. Save, ghi nhận thay đổi, đọc lại nguồn và đích test.
9. Chạy ca dương tính, âm tính và hồi quy theo luồng thực tế.

Đối với các G/L posting thông thường, SAP khuyến nghị phân biệt field theo G/L master/FSG; posting keys 40/50 chuẩn có field status Optional trong phạm vi được mô tả. Sửa posting key chung có phạm vi ảnh hưởng rộng. Xem [Recommendations for Defining Field Status](https://help.sap.com/docs/SAP_ERP/34e83d3c59844048bb8289f00ce23ddd/ec4ad953189a424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Không thay posting key 40 chỉ để một tài khoản chi phí cần thêm Text. Trước hết đánh giá FSG riêng theo account. Nếu thật sự cần thay posting key trong thiết kế, phải phân tích mọi luồng và company code có liên quan; không coi đó là sửa cục bộ.

Không gán một variant mới chỉ chứa hai group học tập cho company code đang dùng nhiều group khác. Phải bảo đảm toàn bộ group mà các G/L đang tham chiếu vẫn được định nghĩa đúng. Ví dụ thực hành cần môi trường và account riêng để phạm vi thay đổi có thể kiểm soát.

## 8. Khác biệt khi làm trên Public Edition

Không đưa thủ tục OB41/OBC4/OBC5 vào hướng dẫn Public Edition như thể có toàn bộ quyền Customizing cổ điển. Cần tìm activity/app được cung cấp cho đúng release, scope và role.

Trong Public Edition, Define Field Status Variants có activity ID 102393 theo KBA của SAP. Nội dung chuẩn có thể không được sửa trực tiếp; SAP hướng dẫn copy group chuẩn sang group riêng để điều chỉnh theo nhu cầu và lưu ý hạn chế xóa. Xem [SAP KBA 2911551: Unable to edit delivered Field Status Group](https://userapps.support.sap.com/sap/support/knowledge/en/2911551).

Với posting key, không giả định có thể tự tạo hoặc thay chuẩn bằng một SSCUI tương đương OB41. SAP có KBA riêng về yêu cầu thay posting key trong Public Edition. Cần xác nhận giới hạn sản phẩm và phương án được hỗ trợ trước khi thiết kế giải pháp. Xem [SAP KBA 3419494: Change posting keys in Public Edition](https://userapps.support.sap.com/sap/support/knowledge/en/3419494).

Một phương pháp phù hợp:

1. Xác nhận yêu cầu là bố cục nhập, dữ liệu bắt buộc hay kiểm tra nghiệp vụ theo điều kiện.
2. Đọc FSG của G/L ở đúng company code.
3. Xác định activity field status được phép dùng và group chuẩn/khách hàng.
4. Nếu phải copy, kiểm tra các field của group mới cùng phạm vi G/L sẽ gán.
5. Đánh giá rule validation hoặc derivation khi yêu cầu không thuộc field status đơn giản.
6. Theo dõi cơ chế ghi nhận/chuyển của đúng loại nội dung.
7. Kiểm chứng tại Test với app và luồng thực tế.

Không thấy Edit trên group chuẩn chưa đủ để kết luận thiếu quyền. Có thể đó là hạn chế của nội dung được cung cấp. Ngược lại, một group khách hàng được phép sửa vẫn cần đúng role và tenant.

Hoàn tất activity trong CBC không thay việc Save cấu hình, gán vào G/L và đọc lại ở đích. Việc rule substitution/validation có vòng đời riêng cũng cần được xác định; không mặc định mọi thay đổi đi cùng một Customizing request.

## 9. Ví dụ: kiểm soát dòng chi phí manual tại V100

### 9.1. Dữ kiện và mục tiêu

Đây là bài học trên S/4HANA on-premise hoặc Private Edition dùng IMG. Company code V100, operating CoA ZOP1 và các G/L của ca đã sẵn sàng. Dùng VND, bỏ qua thuế, ngoại tệ và các khoản phụ.

Yêu cầu:

- Account 642100 chỉ dùng cho nhóm nghiệp vụ manual của ca, ghi nhận chi phí vào cost center.
- Dòng 642100 phải có Cost Center và Text diễn giải.
- Assignment Reference được phép để trống.
- Account đối ứng 338800 là balance sheet account được phép post manual trong ca.
- Không thay field status chung của posting keys 40/50.
- Không mở rộng kết luận này cho mọi chi phí có thể ghi vào order hoặc WBS.

Giả định Cost Center C1001 hợp lệ cho V100 tại ngày test, đúng loại đối tượng của ca; account 642100 được cấu hình liên quan CO phù hợp. Các điều kiện quyền, kỳ, document type và number range đã được xác nhận.

### 9.2. Thiết kế group và assignment

Variant ZFS1 là bản cấu hình học tập đã có đầy đủ group cần cho V100. Nhóm bổ sung hoặc copy group riêng theo quy tắc của hệ:

| Account/company | Group của ca | Cost Center | Text dòng | Assignment Reference |
|---|---|---|---|---|
| 642100 / V100 | ZEXP | Required | Required | Optional |
| 338800 / V100 | ZBAL | Theo thiết kế account đối ứng | Optional | Optional |

Với ZBAL, không tự đặt mọi field thành Suppress. Chỉ giữ hoặc điều chỉnh các field đã được phân tích; tài khoản đối ứng phải tương thích các quy trình thực sự dùng nó.

Đối với 642100, các field còn lại giữ baseline được xác nhận. Nếu nhóm copy một group có trường Required khác, phải xem lại trước khi gán, tránh phát sinh yêu cầu ngoài mục tiêu.

Bảng nguồn điều khiển:

| Field của dòng 642100 | Posting key 40 trong ca | ZEXP | Kết quả kết hợp dự kiến |
|---|---|---|---|
| Cost Center | Optional | Required | Required |
| Text | Optional | Required | Required |
| Assignment Reference | Optional | Optional | Optional |

Trước khi chạy ca, đọc lại V100 → ZFS1, 642100/V100 → ZEXP, các trạng thái trong ZEXP và posting key thực tế. Cùng tên group ở một variant khác không đủ.

Nếu app dùng Debit/Credit thay ô posting key, chọn đúng Nợ/Có trong app. Các key 40/50 trong bảng chỉ mô tả dòng G/L thông thường của tình huống, không ép người dùng nhập một field không có trên giao diện.

### 9.3. Chứng từ dương tính

| Dòng | Account | Nợ | Có | Cost Center | Text |
|---|---|---:|---:|---|---|
| 1 | 642100 | 1.000.000 | 0 | C1001 | Chi phí ca FS-01 |
| 2 | 338800 | 0 | 1.000.000 | Theo thiết kế dòng đối ứng | Đối ứng ca FS-01 |

Kết quả mong đợi:

- Tổng Nợ bằng tổng Có 1.000.000 VND.
- Chứng từ được post tại V100, đúng ngày và kỳ.
- Dòng 642100 giữ C1001 cùng Text.
- Chi phí CO của C1001 khớp 1.000.000 VND theo luồng.
- Assignment Reference để trống không bị chặn riêng bởi field status trong ca.
- Không có thay đổi ngoài phạm vi account/group được thiết kế.

Các giá trị trên là kết quả mong đợi, không phải bằng chứng đã thực hiện. Khi chạy thật, ghi số chứng từ, dòng, company code, thời điểm, user và ảnh/readback phù hợp.

### 9.4. Bộ ca âm tính và hồi quy

| Ca | Thay đổi đầu vào so với ca dương tính | Kết quả dự kiến | Điều được kiểm chứng |
|---|---|---|---|
| FS-02 | Bỏ Text dòng 642100 | Bị yêu cầu bổ sung Text | Required của Text |
| FS-03 | Bỏ Cost Center, không có derivation/default trong ca | Không đạt điều kiện hạch toán | Dữ liệu Cost Center phải có |
| FS-04 | Nhập Cost Center không hợp lệ | Bị kiểm tra giá trị/đối tượng | Required không thay kiểm tra tính hợp lệ |
| FS-05 | Bỏ Assignment Reference | Vẫn post được nếu các điều kiện khác đủ | Optional trong phạm vi |
| FS-06 | Dùng account khác với group khác hợp lệ | Giữ hành vi đã thiết kế cho account đó | Thay đổi không lan ngoài phạm vi |
| FS-07 | Dòng Có 642100 trong nghiệp vụ giảm chi phí hợp lệ của lab | Vẫn áp các yêu cầu phù hợp của ZEXP và key 50 | Không chỉ test phía Nợ |

FS-03 có thể tạo thông báo từ field status hoặc kiểm tra CO tùy app và thời điểm xử lý. Để chứng minh chính xác nguồn Required, cần đối chiếu cấu hình và có ca với Text hoặc một field không chịu kiểm tra CO bổ sung. Không ghi mọi message thiếu account assignment thành lỗi field status.

FS-07 là một nghiệp vụ thử độc lập, không phải hướng dẫn sửa chứng từ đã post bằng cách đổi Nợ thành Có. Nếu test reversal hoặc negative posting, cần ca riêng theo chức năng và quy trình được hỗ trợ.

Giữ dữ liệu mỗi ca rõ ràng. Không lấy một chứng từ đã bị thay đổi nhiều lần mà không ghi trạng thái đầu làm bằng chứng cho mọi kết luận.

## 10. Ví dụ xung đột Required–Suppress

Giả sử dữ kiện chẩn đoán cho dòng 642100 là:

- G/L 642100 tại V100 dùng ZEXP.
- Trong đúng ZFS1/ZEXP, Text là Required.
- Posting key của dòng đặt Text là Suppress.
- Khi nhập, hệ thống báo thiết lập field không tương thích.

Theo ma trận, đây là xung đột. Không có trạng thái cuối hợp lệ chỉ bằng cách cho Suppress “ưu tiên cao hơn”. Người Functional phải xác định nguồn thay đổi và thiết kế đúng.

Quy trình xử lý:

1. Xác nhận đây là posting key và FSG thực tế của dòng lỗi.
2. Đối chiếu baseline, lịch sử thay đổi và các account/company code chịu ảnh hưởng.
3. Xác nhận yêu cầu Text Required của nhóm nghiệp vụ có còn đúng.
4. Xem posting key chung đã bị thay đổi vì mục đích nào, có luồng nào cần giữ không.
5. Chọn cách điều chỉnh phù hợp phạm vi; không chỉ đổi tất cả thành Optional.
6. Đọc lại sau chuyển và chạy lại các ca dương tính/âm tính.
7. Chạy hồi quy các account và nguồn bị tác động bởi đối tượng chung.

Nếu đây là key chuẩn 40 của nhiều company code, việc sửa có thể ảnh hưởng rất rộng. Không thử xung đột bằng cách đổi key chuẩn trong hệ dùng chung chỉ để tạo một lỗi học tập. Có thể phân tích trên giấy hoặc dùng lab cô lập được phép.

Nếu người thực hiện đang xem ZEXP ở nhầm variant, kết luận xung đột có thể sai. Phải tra đầy đủ chuỗi company code → variant → group trước khi chỉnh.

Một bản xử lý tốt nêu “Text Required ở ZEXP, Text Suppress ở posting key X, scope Y, quyết định sửa nguồn Z”, thay vì ghi “mở field lên là xong”.

## 11. Optional trong FSG vẫn có thể cần account assignment CO

Tình huống độc lập:

- Account 642200 là Primary Costs/Revenue phù hợp nghiệp vụ chi phí trong S/4HANA.
- Cost Center trong FSG là Optional.
- Không có cost center/order/WBS hoặc đối tượng CO hợp lệ khác được cung cấp.
- Không có default/derivation được thiết kế cho ca.

Khi hạch toán, hệ thống có thể yêu cầu CO account assignment. Đây là điều kiện nghiệp vụ của account, không chứng minh ma trận Optional đã hoạt động sai.

Cần tách ba mức:

| Mức | Câu hỏi |
|---|---|
| Khả năng nhập | Field có được phép nhập trên app/nguồn không? |
| Tính đầy đủ | Đã có đối tượng CO cần thiết theo nghiệp vụ chưa? |
| Tính hợp lệ | Đối tượng đó đúng loại, hiệu lực, tổ chức và trạng thái không? |

Nếu nghiệp vụ cho phép cost center hoặc order hoặc WBS, yêu cầu một trong các đối tượng hợp lệ không giống bắt buộc riêng Cost Center trên mọi dòng. Đặt Cost Center Required có thể làm khó một luồng hợp lệ dùng order.

Một default account assignment chỉ nên được thêm khi thể hiện đúng ý nghĩa nghiệp vụ. Không gán mọi chi phí lỗi về một cost center chung để hệ thống post được mà bỏ qua tác động báo cáo.

SAP có ví dụ KI235 trong goods receipt và điều kiện default account assignment tại [SAP KBA 2741518](https://userapps.support.sap.com/sap/support/knowledge/en/2741518). Dùng nó để hiểu lớp nguyên nhân; việc chọn default và phạm vi áp dụng phải dựa trên thiết kế thực tế.

Trong ECC, xử lý cost element theo mô hình ECC tương ứng; trong S/4HANA, cost element gắn với G/L master. Không dùng sự khác nhau giữa hai mô hình để kết luận chỉ cần đổi field status.

## 12. Kiểm chứng luồng tích hợp MM–FI–CO

### 12.1. Dữ kiện một ca mua hàng tiêu dùng

Đây là ca riêng với account 642200; không dùng group manual ZEXP ở ví dụ trước nếu Text Required không phù hợp dữ liệu nguồn.

Giả định:

- PO tiêu dùng trực tiếp có account assignment phù hợp, ghi chi phí cho C1001.
- Mua 10 đơn vị × 100.000 VND = 1.000.000 VND.
- Goods receipt có giá trị theo cấu hình của ca.
- Nhận đủ và invoice cùng quantity/giá.
- Bỏ qua thuế, ngoại tệ, phụ phí và chênh lệch.
- G/L 642200 có FSG tương thích: Cost Center được phép và yêu cầu theo thiết kế; Text không bị buộc nhập một cách mà nguồn không cung cấp.
- Các G/L GR/IR và supplier reconciliation có điều khiển phù hợp từng vai trò.

Bảng kiểm tra nguồn và đích:

| Bước | Dữ liệu cần xem | Kết quả mong đợi |
|---|---|---|
| PO | G/L chi phí, company code, account assignment C1001 | Đúng phạm vi nghiệp vụ |
| Goods receipt | Quantity/giá trị, dữ liệu truyền từ tham chiếu | Chi phí được ghi theo ca |
| FI từ goods receipt | Account, Nợ/Có, Cost Center và các trường liên quan | Đúng 642200/C1001, không mất dữ liệu |
| Invoice | Tham chiếu PO/GR, công nợ và GR/IR | Khớp 1.000.000 VND |
| CO | Chi phí của C1001 | Khớp phát sinh theo ca |

Bút toán khái quát dưới các giả định:

| Bước | Nợ | Có | Số tiền |
|---|---|---|---:|
| Goods receipt có giá trị | Chi phí 642200, C1001 | GR/IR | 1.000.000 VND |
| Supplier invoice | GR/IR | Nhà cung cấp qua reconciliation | 1.000.000 VND |

Nếu ca dùng non-valuated GR, dịch vụ hoặc account assignment khác, thời điểm hạch toán có thể khác. Không dùng bảng trên thay hướng dẫn của quy trình thực tế.

### 12.2. Tại sao test manual không đủ?

Một app journal entry có thể cho người dùng nhập Cost Center và Text, trong khi chứng từ tự động nhận chúng từ PO, order hoặc logic khác. Nếu chỉ test manual, nhóm có thể bỏ sót trường bị suppress ở nguồn hoặc nguồn không cung cấp field bắt buộc.

Movement type và ứng dụng hàng hóa có field selection riêng. SAP mô tả các lớp điều khiển field của goods movement tại [Setting Up Movement Types](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/setting-up-movement-types-1).

Khi lỗi tích hợp:

1. Xem dòng FI/G/L thực sự bị lỗi, không chỉ dòng vật tư ở màn hình đầu.
2. Kiểm tra field được nguồn cung cấp từ đâu.
3. Đối chiếu FSG, posting key và field selection của luồng.
4. Kiểm tra dữ liệu tham chiếu và account assignment.
5. Đánh giá default/derivation hoặc validation nếu có.
6. Sửa đúng thiết kế ở nguồn kiểm soát, rồi test lại cả chứng từ nguồn và bút toán.

Không làm field FI Optional chỉ vì một nguồn chưa truyền dữ liệu mà nghiệp vụ cần. Cần xác định yêu cầu dữ liệu có đúng cho dòng/account đó không và cách cung cấp được hỗ trợ.

Cũng không thêm Text Required vào một group dùng cho hàng loạt account tự động mà chưa khảo sát dữ liệu nguồn. Nếu cần tách manual với integration, thiết kế group/account hoặc rule theo điều kiện phù hợp, không giả định một thay đổi FSG đáp ứng mọi nguồn.

### 12.3. Hồi quy theo nơi sử dụng

Tùy phạm vi đối tượng chung, cần kiểm tra:

- Hạch toán manual FI cho các account bị gán group mới.
- Supplier/customer invoice qua các key và reconciliation liên quan.
- Goods receipt, goods issue hoặc invoice verification theo MM.
- Billing SD nếu dùng account/group chịu tác động.
- Xuất vật tư, xác nhận hoặc settlement PP/CO khi cùng account được dùng.
- Quy trình tự động cuối kỳ, interface hoặc API có liên quan.

Không cần chạy mọi quy trình ERP cho một thay đổi nhỏ đã được khoanh phạm vi. Nhưng phạm vi test phải phản ánh nơi dùng thực tế, không chỉ một account mà người yêu cầu đang nhìn.

## 13. Phân biệt giao diện, dữ liệu và interface

Một field không hiển thị trong app có thể do app không hỗ trợ, người dùng ẩn cột hoặc extension/UI adaptation, bên cạnh field status. Trước khi sửa cấu hình FI, xác nhận cùng account/company code ở giao diện khác được hỗ trợ có hành vi gì.

Ngược lại, thêm cột hoặc làm field hiện trên UI không tự bỏ kiểm tra backend. Một giá trị sai vẫn có thể bị từ chối dù người dùng nhập được.

API và upload có cấu trúc dữ liệu riêng. Không mặc định mọi cờ Required trên một màn hình trở thành cùng một kiểm tra và cùng thời điểm ở mọi API. Phải đọc schema/chức năng được hỗ trợ, validation và phản hồi cụ thể; test qua chính kênh tích hợp sẽ dùng.

Một bản ghi test interface cần payload hoặc mẫu dữ liệu đã được quản lý, field mapping, account/company code, thông báo và chứng từ tạo ra. Không suy từ việc UI manual thành công rằng interface chắc chắn truyền đủ account assignment.

Nếu substitution thay giá trị sau nhập, đọc lại giá trị cuối của chứng từ. Người dùng đã nhìn thấy C1001 trên màn hình chưa chứng minh journal entry cuối vẫn ghi C1001 nếu có logic khác tác động.

## 14. Truy vết lỗi nhập liệu theo trình tự

Thu thập trước: app/giao dịch, hệ/client/tenant, company code, account, dòng, Nợ/Có, posting key nếu có, document type, field và thông báo đầy đủ.

Sau đó kiểm tra:

1. **Đúng dòng chưa?** Một chứng từ có nhiều account/group khác nhau; lỗi có thể nằm ở dòng thuế, chênh lệch hoặc đối ứng tự sinh.
2. **Đúng variant chưa?** Đọc assignment của company code.
3. **Đúng group chưa?** Đọc G/L ở chính company code đó.
4. **Trạng thái field là gì?** So group với posting key thực tế.
5. **App/nguồn có hỗ trợ và cung cấp field không?**
6. **Giá trị có hợp lệ không?** Kiểm tra master data, tổ chức, hiệu lực và trạng thái.
7. **Có kiểm tra bổ sung không?** Account type, tax, CO, splitting, validation/substitution.
8. **Đích có đúng phiên bản không?** Readback sau chuyển, không dùng ảnh nguồn thay thế.

| Thông báo/hiện tượng | Hướng phân loại |
|---|---|
| Field Required nhưng không có giá trị | Kiểm tra nguồn Required và khả năng cung cấp |
| Field rules không nhất quán | Tìm cặp Required–Suppress hoặc điều kiện mâu thuẫn |
| Field không có trên màn hình | App, field status, source control, UI |
| Có giá trị nhưng không hợp lệ | Master data và điều kiện nghiệp vụ |
| CO object vẫn bị yêu cầu | Loại account, true assignment, derivation/substitution |
| Không có quyền | Security, không phải chỉ field layout |
| Kỳ đóng | Posting period và ngày, không sửa FSG |
| Chỉ lỗi tự động, manual đạt | Dữ liệu nguồn và kênh tích hợp |

Đừng sửa nhiều lớp cùng lúc để thử. Ghi baseline, giả thuyết, thay đổi và kết quả từng bước để biết nguyên nhân nào thực sự được giải quyết.

Với các chứng từ đã post, quy tắc thay đổi có thể giới hạn field được sửa. Làm field Optional khi nhập không đồng nghĩa được thay dữ liệu của chứng từ đã post. Không sửa trực tiếp dữ liệu lưu để né quy trình chỉnh/đảo được hỗ trợ.

## 15. Quản lý thay đổi, tác động dữ liệu cũ và bằng chứng

Thay field status có thể tác động việc hiển thị hoặc thay đổi chứng từ cũ theo chức năng. SAP lưu ý rằng field bị suppress về sau có thể không còn thấy ở màn hình liên quan; field đổi thành Required có thể tạo yêu cầu khi thay đổi chứng từ. Xem [Linking Field Status Definitions — Changing Field Status](https://help.sap.com/docs/PRODUCT_ID/a8aaa72cb39a48528b39b61623c15baa/ef4ad953189a424de10000000a174cb4.html).

Vì vậy, ngoài tạo chứng từ mới, cần đánh giá việc xem/sửa dữ liệu cũ trong phạm vi sử dụng. Không khẳng định thay trạng thái sẽ xóa hoặc tự điền dữ liệu lịch sử.

Hồ sơ tối thiểu:

| Nhóm bằng chứng | Nội dung cần giữ |
|---|---|
| Yêu cầu | Field nào, account/company nào, giao dịch nào và lý do |
| Baseline | Variant/group, posting key và giá trị trước thay đổi |
| Phạm vi dùng chung | Company code, account và nguồn bị tác động |
| Quyết định | Thiết kế giữ/sửa/copy, tham chiếu chấp nhận |
| Thực hiện | Đối tượng thay đổi, người làm, gói và phiên bản |
| Readback | Nguồn và đích kiểm thử đúng khóa |
| Test | Đầu vào, thông báo, chứng từ FI, CO và nguồn liên quan |
| Tồn tại | Điểm chưa hỗ trợ/chưa test cùng người xử lý |

Trong chuyển cấu hình, phân biệt nội dung FSG/variant với assignment ở G/L master và các rule liên quan. Không giả định chuyển một request có tên “field status” đã mang đủ mọi phần. Xác nhận cơ chế của từng đối tượng và đọc lại tại đích.

Một test không cho post khi thiếu Text cần ghi rõ đây là kết quả mong đợi, không đánh dấu thất bại chỉ vì màn hình báo lỗi. Ngược lại, post được với Text trống khi Text phải Required là test thất bại dù chứng từ cân bằng.

## 16. Bài tập thực hành độc lập

### Đề bài

Một hệ S/4HANA Private Edition có company code T100 dùng field status variant ZV01. G/L 660100 tại T100 dùng group ZC01. Nhóm muốn Cost Center và Text bắt buộc cho nhóm bút toán manual dùng account này.

Dữ kiện:

- Trong ZV01/ZC01, Cost Center là Required, Text là Required.
- Posting key 40: Cost Center Optional, Text Suppress.
- Một người kiểm tra ZC01 ở variant ZV02 và thấy Text Optional.
- Account 660100 liên quan CO.
- Cost Center C10 tồn tại nhưng hết hiệu lực trước ngày test.
- App nhập journal dùng cột Debit/Credit, không có ô posting key.
- Cùng ZC01 còn được gán cho account dùng bởi một interface tự động chưa gửi Text.
- Người thực hiện muốn đổi toàn bộ field trong key 40 thành Optional và đánh dấu đã xong, không cần test lại.

Hãy trả lời:

1. Tính trạng thái kết hợp của Cost Center và Text theo dữ kiện thực tế.
2. Vì sao xem group ở ZV02 không đủ?
3. Phân biệt lỗi field status với lỗi hiệu lực C10.
4. Người dùng cần nhập gì khi app không có ô posting key?
5. Đề xuất cách khoanh phạm vi thay đổi và bộ test tối thiểu.
6. Xác định bằng chứng trước khi kết luận yêu cầu đạt.
7. Giải thích vì sao phương án đổi hàng loạt key 40 chưa đủ cơ sở.

Bài phụ độc lập: account chi phí có Cost Center Optional trong FSG, nhưng chứng từ không có bất kỳ CO object hợp lệ nào và hệ thống báo yêu cầu account assignment. Hãy đánh giá kết luận “Optional nên hệ thống không được yêu cầu CO object” và đề xuất hướng kiểm tra.

### Gợi ý tự đối chiếu

Cost Center kết hợp Optional và Required thành Required. Text kết hợp Suppress với Required thành xung đột. Không có trạng thái hợp lệ chỉ bằng cách cho một bên thắng.

T100 dùng ZV01; vì vậy phải xem ZC01 trong ZV01. Cùng mã group ở ZV02 có thể mang nội dung khác và không phải cấu hình đang được áp dụng.

C10 hết hiệu lực là vấn đề master data/ngày của đối tượng. Dù field hiển thị đúng và được điền, giá trị vẫn có thể bị từ chối. Cần dùng cost center hợp lệ của ca hoặc xử lý dữ liệu theo quy trình, không đổi FSG để tránh kiểm tra.

Với app Debit/Credit, người dùng nhập account, phía Nợ/Có và dữ liệu cần theo app. Posting key được hệ thống xác định; chẩn đoán dựa trên dòng thực tế, không tìm một ô không có.

Phải khảo sát nơi dùng chung ZC01 và key 40. Có thể cần group riêng cho nghiệp vụ manual hoặc một phương án theo điều kiện, đồng thời giữ luồng interface có thiết kế phù hợp. Không thêm Text giả cho mọi interface chỉ để vượt kiểm tra.

Bộ test gồm: đầy đủ dữ liệu hợp lệ; thiếu Text; thiếu Cost Center khi không có derivation; Cost Center không hợp lệ; hồi quy account/interface dùng group liên quan; kiểm tra phía Có nếu thuộc phạm vi. Đọc lại cả nguồn và đích, ghi chứng từ cùng giá trị cuối và chi phí CO.

Không đổi hàng loạt key 40 vì nó có phạm vi dùng rộng và có thể chứa các kiểm soát hợp lệ khác. Cần xác nhận baseline, mục tiêu, nơi dùng và chọn thay đổi tối thiểu đủ đáp ứng; sau đó test thực tế.

Ở bài phụ, Optional chỉ không bắt buộc riêng trường Cost Center từ field status. Nghiệp vụ CO vẫn có thể cần một đối tượng thật phù hợp. Kiểm tra G/L/cost element category, nguồn account assignment, hiệu lực/phạm vi, default và substitution. Không biến tất cả account chi phí thành Cost Center Required nếu nghiệp vụ cho phép order/WBS hoặc đối tượng khác.

## 17. Tiêu chí hoàn tất

Cấu hình kiểm soát nhập liệu đủ cơ sở nghiệm thu khi đúng posting key/account type/Nợ–Có; field status của account và posting key không mâu thuẫn; các trường cần thiết được cung cấp và có giá trị hợp lệ; các quy tắc FI–CO cùng điều kiện ứng dụng được đáp ứng.

Bằng chứng cần bao gồm cả ca bị chặn đúng và ca hạch toán đúng, tại môi trường đích và qua các nguồn thực sự bị ảnh hưởng. Khi đó, SAP Functional có thể giải thích không chỉ field nào xuất hiện, mà cả dữ liệu nào đã tạo nên chứng từ, bút toán và báo cáo liên phân hệ.
