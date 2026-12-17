# Xác định quốc gia, phạm vi bản địa hóa và chính sách áp dụng trước khi cấu hình

## 1. Bối cảnh và mục tiêu

Một tập đoàn triển khai SAP tại nhiều quốc gia không thể dùng một bộ mã thuế, một cách quy đổi ngoại tệ và một mẫu báo cáo pháp định cho mọi công ty. Ngay cả hai giao dịch do **cùng company code** ghi sổ cũng có thể có cách xử lý thuế khác nhau: bán hàng trong nước, xuất khẩu, mua dịch vụ xuyên biên giới, nhập hàng qua hải quan hoặc chuyển hàng giữa các pháp nhân.

Trong phạm vi **SAP_FUNCTIONAL**, người triển khai phải **cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics**, đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ**. Vì vậy, trước khi cấu hình SAP FI/SD/MM liên quan **thuế và ngoại tệ**, cần xác định rõ:

- **Ai** là pháp nhân phát sinh nghĩa vụ, đăng ký và kê khai thuế ở đâu?
- **Giao dịch nào** diễn ra ở quốc gia nào, hàng hóa/dịch vụ đi từ đâu tới đâu?
- **Chính sách nào** được áp dụng tại **ngày hiệu lực** tương ứng, có ngoại lệ hay chứng từ chứng minh gì?
- **Bản địa hóa (localization)** nào được phiên bản SAP và mô hình triển khai hiện tại hỗ trợ?
- **Tiền tệ** nào dùng cho giao dịch, hạch toán, báo cáo tập đoàn và nghĩa vụ thuế; tỷ giá và thời điểm chuyển đổi lấy từ đâu?

Bài học thuộc chương **Thuế và ngoại tệ** và hướng dẫn **khảo sát – ra quyết định – ghi nhận bằng chứng – phê duyệt phạm vi**, trước khi tạo tax code, condition record, G/L account, exchange rate hoặc giao diện báo cáo. Đây là phương pháp phân tích nghiệp vụ, **không cung cấp mức thuế suất hay kết luận pháp lý đang có hiệu lực** cho một nước cụ thể.

Sau bài này, người học có thể:

1. Phân biệt **quốc gia pháp nhân**, **quốc gia đăng ký thuế**, **địa điểm giao dịch**, **quốc gia báo cáo** và **currency area**.
2. Lập **country/localization scope matrix** cho một chương trình SAP.
3. Chuyển yêu cầu thuế và ngoại tệ đã xác nhận thành **quyết định cấu hình có chủ sở hữu, hiệu lực và trường hợp kiểm thử**.
4. Nhận diện điểm nối dữ liệu chủ và chứng từ giữa **SD, MM, FI/CO, Treasury, eDocument/DRC**.
5. Phát hiện yêu cầu còn thiếu bằng chứng và ngăn việc cấu hình dựa trên phỏng đoán.

## 2. Bốn câu hỏi phải trả lời trước khi nói đến tax code

### 2.1. Công ty nào chịu trách nhiệm?

Trong SAP, **company code** là đơn vị kế toán có bộ sổ và báo cáo tài chính riêng theo thiết kế tổ chức. Company code có quốc gia và đồng tiền công ty; đây là dữ liệu nền quan trọng, nhưng **quốc gia của company code không phải quy tắc duy nhất để xác định mọi loại thuế của từng giao dịch**.

Cần lập danh mục ít nhất:

| Thông tin | Ví dụ câu hỏi khảo sát | Bằng chứng/nguồn cần có |
|---|---|---|
| Pháp nhân và company code | Pháp nhân VN-A được thể hiện bởi company code nào? Có nhiều công ty con hay chi nhánh? | Sơ đồ pháp nhân, company code design, quyết định phạm vi triển khai |
| Đăng ký thuế | Pháp nhân có những tax registrations ở quốc gia/vùng nào? Số đăng ký nào gắn với từng loại nghiệp vụ? | Hồ sơ đăng ký đã được bộ phận thuế xác nhận |
| Cơ sở hoạt động | Plant, storage location, sales office, branch hoặc permanent establishment nằm ở đâu? | Danh sách địa điểm, pháp lý và sơ đồ tổ chức logistics |
| Đơn vị lập báo cáo | Khai thuế tập trung theo pháp nhân, chi nhánh, business place hay đơn vị khác? | Yêu cầu cơ quan quản lý và phương án reporting được duyệt |
| Quyền sở hữu hàng | Hàng do công ty sở hữu, ký gửi hay thuộc đối tác? | Hợp đồng, Incoterms/điều kiện giao, ownership và special stock |

Các mô hình **business place, section code, tax jurisdiction, branch** và định danh đăng ký thuế có cách dùng **khác nhau theo quốc gia và sản phẩm SAP**. Không tạo một trường hay một cấp tổ chức chung rồi ép tất cả quốc gia dùng giống nhau.

### 2.2. Giao dịch diễn ra ở những đâu?

Một giao dịch mua/bán có thể liên quan đồng thời:

1. **Nước của người bán / người mua** hoặc nhà cung cấp dịch vụ.
2. **Nơi giao hàng** (ship-from/ship-to), nơi hàng được nhập khẩu hoặc xuất khẩu.
3. **Nơi tiêu dùng/cung cấp dịch vụ** theo quy định được áp dụng.
4. **Nơi đăng ký và nghĩa vụ kê khai thuế**, kể cả trường hợp một pháp nhân có đăng ký ở ngoài nước thành lập.
5. **Nước của người thanh toán hoặc người thụ hưởng**, ngân hàng và tiền tệ sử dụng.

Ví dụ: một company code đặt tại Việt Nam mua linh kiện của nhà cung cấp tại nước A, giao thẳng tới plant ở nước B và thanh toán bằng USD. **Quốc gia bán hàng của nhà cung cấp**, **địa điểm nhập hàng**, **đăng ký thuế có liên quan** và **đồng tiền thanh toán** là những chiều khác nhau. Không được suy ra một tax code chỉ từ country trên vendor master hoặc invoice currency USD.

### 2.3. Chính sách áp dụng cho loại giao dịch nào, trong thời gian nào?

Không thể xác định đúng thuế nếu chưa biết **loại hàng hóa/dịch vụ**, vai trò bên bán/bên mua, ngày phát sinh nghĩa vụ, chứng từ, miễn/giảm, điều kiện hợp đồng và quy định hiệu lực.

Mỗi quyết định cần đi kèm **ngày bắt đầu hiệu lực**, **ngày kết thúc nếu có**, **nguồn quy định**, **người diễn giải/duyệt**, **sản phẩm/dịch vụ chịu áp dụng** và **quy tắc xử lý ngoại lệ**. Thuế suất có thể thay đổi theo giai đoạn; chính sách phải được phiên bản hóa thay vì xóa đè và áp cho chứng từ quá khứ.

### 2.4. SAP nào và mức bản địa hóa nào đang có?

Cần xác nhận **SAP ECC hay SAP S/4HANA**, phiên bản/release, **on-premise, private cloud hay public cloud**, country scope đã được sản phẩm hỗ trợ, các thành phần đã triển khai và phương thức mở rộng được phép. Một số giao dịch SAP GUI cổ điển hoặc tùy chỉnh trực tiếp có thể **không dùng được** trong SAP S/4HANA Cloud Public Edition; tại đó phải áp dụng **configuration activities, ứng dụng và extension points được hỗ trợ**.

Không mặc định rằng một quốc gia đã có đủ **e-invoicing, withholding tax, báo cáo thuế, bank format, foreign-currency valuation** chỉ vì được liệt kê trong danh sách localization. Cần kiểm tra **phạm vi chức năng cho từng release**, điều kiện kích hoạt, giấy phép nếu có và yêu cầu tích hợp bên thứ ba.

## 3. Phân biệt quốc gia, nghĩa vụ thuế và bản địa hóa

| Khái niệm | Trả lời câu hỏi | Ví dụ mang tính minh họa |
|---|---|---|
| **Country of company code** | Sổ pháp nhân được thiết lập ở quốc gia nào? | VN01 thuộc pháp nhân đăng ký tại Việt Nam |
| **Tax registration country/jurisdiction** | Ở đâu pháp nhân phải đăng ký, kê khai hoặc nộp thuế cho một phạm vi nghiệp vụ? | VN01 có thể cần kiểm tra nghĩa vụ phát sinh tại nước giao dịch khác |
| **Place of supply / import / consumption** | Theo quy định liên quan, giao dịch chịu quản lý tại địa điểm nào? | Hàng nhập đến plant ở nước B cần kiểm tra quy tắc nhập khẩu tại B |
| **Localization country/version** | SAP và giải pháp tích hợp hỗ trợ các đặc thù chức năng cho quốc gia nào? | Một country version có mẫu báo cáo/định dạng chứng từ theo release |
| **Company code / group / document currency** | Ghi sổ và trình bày tiền ở đơn vị nào? | VND cho company code, USD cho giao dịch, EUR hoặc USD cho báo cáo nhóm |
| **Tax reporting currency** | Hồ sơ khai/đối soát thuế phải thể hiện tiền tệ nào và quy đổi ra sao? | Do chính sách tại jurisdiction liên quan quyết định, không mặc định theo invoice currency |

**Localization** không đồng nghĩa chỉ có **dịch ngôn ngữ giao diện**. Phạm vi này có thể bao gồm cách xác định và kê khai thuế, chứng từ điện tử, dữ liệu nhận diện pháp nhân, thanh toán ngân hàng, nghiệp vụ khấu trừ tại nguồn, các báo cáo pháp định, đặc thù hạch toán, chuẩn dữ liệu và kết nối với cơ quan thuế.

~~~mermaid
flowchart TD
    A["Chứng từ / luồng nghiệp vụ thực tế"] --> B["Pháp nhân, đăng ký thuế, các quốc gia liên quan"]
    B --> C["Phân loại nghiệp vụ và điểm phát sinh nghĩa vụ"]
    C --> D["Chính sách đã xác nhận + ngày hiệu lực"]
    D --> E["Yêu cầu về tax determination, chứng từ, báo cáo"]
    D --> F["Yêu cầu tiền tệ, tỷ giá, định giá"]
    E --> G["Kiểm tra country localization + SAP release"]
    F --> G
    G --> H["Fit/gap, phương án SAP / tích hợp"]
    H --> I["Decision log và phê duyệt"]
    I --> J["Thiết kế cấu hình / integration / test cases"]
~~~

## 4. Thu thập phạm vi country/localization một cách có kiểm soát

### 4.1. Danh mục tổ chức và luồng giao dịch

Lập **bản đồ các chiều** chứ không chỉ danh sách “nước đã triển khai”:

| Chiều | Thuộc tính tối thiểu |
|---|---|
| Pháp nhân và hệ thống | Legal entity ID, company code, SAP release/deployment, ngày go-live |
| Địa điểm | Country/region, plant, storage location, sales organization, purchasing organization, địa điểm cung cấp dịch vụ |
| Thuế | Tax registration IDs, jurisdiction, loại thuế, tax return/reporting unit, policy owner |
| Nghiệp vụ | P2P, O2C, import/export, intercompany, dịch vụ xuyên biên giới, advance, credit/debit memo |
| Đối tác | Business partner role, tax identification, địa chỉ giao hàng/lập hóa đơn, tax classification nếu áp dụng |
| Tiền tệ | Company code currency, document currencies, group/ledger currencies, tax reporting currency, nguồn tỷ giá |
| Bằng chứng | Văn bản chính sách, hợp đồng mẫu, mẫu chứng từ, report đang sử dụng, chấp thuận của Finance/Tax |

Với mỗi luồng, xác định **đầu nguồn → SAP document → FI document → báo cáo**. Điều này tránh thiết kế đúng tax code tại FI nhưng dữ liệu vận chuyển ở SD/MM không đủ để quyết định thuế.

### 4.2. Phân lớp yêu cầu

| Nhóm yêu cầu | Cần làm rõ trước cấu hình | Dạng đầu ra |
|---|---|---|
| **Thuế gián thu** (VAT/GST/sales tax và loại tương tự) | Phạm vi áp dụng, loại hàng/dịch vụ, điều kiện miễn/không chịu, chứng từ nguồn, ngày hiệu lực, quy tắc hoàn/điều chỉnh | Tax policy & determination matrix |
| **Thuế khấu trừ tại nguồn (withholding tax)** | Đối tượng phải khấu trừ, giao dịch, cơ sở tính, thời điểm, chứng nhận miễn/giảm, trách nhiệm kê khai | WHT type/code requirements và dữ liệu BP |
| **Thuế và phí nhập khẩu** | Địa điểm nhập, hồ sơ hải quan, cấu phần thuế/phí, cách vốn hóa/chi phí, đơn vị quản lý | Import process map và account assignment policy |
| **Chứng từ và báo cáo pháp định** | Loại hóa đơn, numbering, eInvoice/eDocument, kỳ kê khai, mẫu tờ khai, dữ liệu bắt buộc, kết nối/cơ chế ký | Localization coverage & reporting requirements |
| **Ngoại tệ** | Tỷ giá pháp định/ghi sổ, ngày lấy tỷ giá, loại tỷ giá, hạch toán chênh lệch, đánh giá cuối kỳ, parallel currencies | Currency & FX valuation policy |
| **Sổ sách và kế toán địa phương** | GL mapping, chứng từ, retention, chuẩn trình bày, segment/branch nếu bắt buộc | Accounting/reporting mapping |
| **Ngoại lệ và thay đổi luật** | Hóa đơn cũ điều chỉnh sau khi đổi quy định, hủy/return, dịch vụ nhiều kỳ, miễn giảm có điều kiện | Exception register & effective-date matrix |

**Không đồng nhất** “thuế suất 0%”, “miễn thuế”, “không chịu thuế” và “không nằm trong phạm vi” nếu luật/thiết kế báo cáo phân biệt những trạng thái đó. Dù số tiền thuế đều bằng 0 tại một chứng từ, **mã phân loại và cách lên tờ khai** có thể khác nhau.

### 4.3. Từ yêu cầu đến quyết định có thể kiểm toán

Mỗi chính sách cần một dòng trong **decision log**:

| Trường bắt buộc | Nội dung |
|---|---|
| Decision ID và version | Mã không đổi khi sửa; phiên bản có lịch sử |
| Country/jurisdiction + legal entity | Phạm vi địa lý, pháp nhân, tax registration |
| Business scenario | Mua/bán, hàng/dịch vụ, khách hàng/nhà cung cấp và điều kiện giao |
| Tax treatment / currency rule | Quy tắc cần triển khai; không chỉ ghi tên tax code |
| Effective from/to và tax point | Ngày bắt đầu/kết thúc, nghiệp vụ xác định thời điểm áp dụng |
| Legal/policy reference | Quy định, hướng dẫn hoặc chính sách nội bộ có phiên bản, ngày công bố/hiệu lực |
| Business owner và approver | Finance/Tax/local compliance xác nhận; IT/functional mô tả giải pháp |
| SAP mapping và fit/gap | Standard localization, cấu hình, add-on, external engine hay thủ công có kiểm soát |
| Test case + expected outcome | Chứng từ đầu vào, tax base, số tiền, tài khoản, báo cáo, tình huống điều chỉnh |
| Status / open issue | Proposed, In review, Approved, Blocked; lý do còn thiếu |

Nếu tài liệu nguồn chưa được phê duyệt, đặt trạng thái **Pending policy approval**. Không coi việc hệ thống có sẵn một tax code là bằng chứng rằng mã đó phù hợp luật hiện hành.

## 5. Thiết kế các luồng nghiệp vụ làm nền cho chính sách

### 5.1. Bảng scenario bắt buộc đối với P2P, O2C và FI

| Luồng | Những câu hỏi về country/policy | Chứng từ và điểm phát sinh |
|---|---|---|
| **Mua hàng trong nước (P2P)** | Nhà cung cấp đăng ký ở đâu; hàng/dịch vụ thuộc nhóm nào; thuế đầu vào có được khấu trừ không; ngày/loại chứng từ nào có giá trị? | PO, goods receipt/service entry, supplier invoice, FI posting, tax reporting |
| **Nhập khẩu hàng hóa** | Địa điểm nhập khẩu, người đứng tên, cơ sở tính thuế/phí, tờ khai hải quan; xử lý vào trị giá hàng hay chi phí? | PO, nhập kho, chứng từ hải quan/charge, invoice, FI/MM |
| **Mua dịch vụ xuyên biên giới** | Điểm cung cấp/tiêu dùng dịch vụ, cơ chế tự tính/khấu trừ hoặc WHT nếu có, điều kiện hợp đồng | Service PO/contract, supplier invoice, WHT/FI, báo cáo |
| **Bán hàng nội địa (O2C)** | Ship-from/ship-to, tax classification, loại hàng, thời điểm xác định thuế, loại hóa đơn | Sales order, delivery, billing, FI revenue/tax, eDocument |
| **Xuất khẩu / bán xuyên biên giới** | Chứng từ chứng minh, địa điểm giao, điều kiện hưởng chế độ nếu có; cơ quan/đơn vị kê khai | Delivery/export proof, billing, FI, báo cáo |
| **Intercompany / stock transfer** | Hai đơn vị có cùng hay khác pháp nhân; hàng chuyển qua biên giới; có billing/tax event không? | STO/transfer, intercompany billing nếu áp dụng, FI reconciliation |
| **Credit memo, return, hủy hóa đơn** | Điều chỉnh theo thuế suất/chính sách của chứng từ gốc hay chính sách ngày mới? Quy trình chứng minh và tham chiếu? | Return, credit/debit memo, reversal, eDocument adjustment |
| **Thanh toán ngoại tệ, clearing** | Đồng tiền hóa đơn, ngày/rate áp dụng, thực hiện chênh lệch tỷ giá, WHT tại thời điểm nào? | AR/AP open item, payment, clearing, FX difference |
| **Đánh giá cuối kỳ** | Khoản mục tiền tệ nào phải đánh giá, tỷ giá nguồn, phương pháp và xử lý hoàn nhập? | Valuation run, FI journal, reporting/closing |

Các nhãn như **reverse charge**, **zero-rating**, **tax exemption**, **WHT** hoặc **import VAT** chỉ là **khả năng cần đánh giá theo jurisdiction và nghiệp vụ thực tế**. Không gán mặc định một nhãn cho mọi giao dịch “nước ngoài”.

### 5.2. Những trường dữ liệu phải được cấp ở đầu nguồn

- **Business partner:** quốc gia/địa chỉ, tax registration/identification numbers, customer/vendor tax classification, thông tin WHT và hiệu lực chứng nhận nếu được yêu cầu.
- **Material/service:** tax classification, product/service category, commodity/customs code nếu cần, phân biệt hàng hóa với dịch vụ.
- **Sales order/delivery:** ship-from, ship-to, tax destination, sales organization, incoterms, điều kiện giao và tham chiếu bằng chứng xuất khẩu khi chính sách cần.
- **Purchase order/invoice:** vendor, plant/place of supply, loại dịch vụ, tax code đề xuất, thông tin tax base và hải quan.
- **FI document:** company code, posting/document/tax dates nếu có, document currency, local/ledger currencies, tax code, tax GL, WHT details, reference.

Nếu một thuộc tính bắt buộc thiếu ở **master data**, việc sửa điều kiện thuế ở khâu billing hoặc invoice có thể không giải quyết được nguyên nhân. Cần xác định **ai chịu trách nhiệm cấp/sửa master data** và kiểm soát thay đổi theo thời gian.

## 6. Country localization: đánh giá khả năng SAP trước khi đề xuất giải pháp

**Localization coverage** là một phần của **fit–gap analysis**. Đối với từng country và mỗi reporting unit, phân loại yêu cầu theo:

1. **Đã được SAP chuẩn hỗ trợ:** xác nhận release, chức năng, điều kiện kích hoạt, dữ liệu cần cấu hình và giới hạn.
2. **Hỗ trợ qua giải pháp SAP bổ sung hoặc tích hợp:** ví dụ bộ chức năng **SAP Document and Reporting Compliance (DRC)**, giải pháp nộp tờ khai/chứng từ điện tử hoặc hệ thống thuế bên ngoài khi phù hợp.
3. **Cần thiết kế mở rộng có kiểm soát:** xác định extension point, dữ liệu, owner, bảo trì khi thay đổi luật; không dùng custom nếu không được deployment cho phép.
4. **Nằm ngoài phạm vi triển khai:** ghi rõ phương án vận hành, dữ liệu xuất, bên chịu trách nhiệm và rủi ro.

| Đặc thù quốc gia | Câu hỏi kiểm tra độ phủ |
|---|---|
| Cách xác định thuế | SAP tax procedure/condition technique có biểu diễn được cấu trúc chính sách và ngoại lệ? |
| Chứng từ điện tử | Có format, numbering, ký/gửi/nhận status, xác nhận từ cơ quan thuế hoặc nhà cung cấp dịch vụ phù hợp? |
| Báo cáo pháp định | Có field, kỳ, phân loại, số đăng ký, định dạng và cơ chế đối chiếu với FI tax items? |
| WHT | Loại và thời điểm khấu trừ, exemption, certificate, báo cáo và clearing có được hỗ trợ? |
| Kế toán / tiền tệ | Sổ địa phương, parallel currencies, FX valuation, rounding và tax reporting currency có đáp ứng? |
| Lưu trữ và kiểm toán | Số chứng từ, dữ liệu tham chiếu, thông điệp gửi/nhận và lịch sử chỉnh sửa được giữ đúng quy định? |

**Không** lấy tên giao dịch cổ điển làm xác nhận chức năng đã có. Trong hệ thống SAP GUI, có thể bắt gặp **FTXP** (tax codes), **OB40** (tax account determination), **OB08** (exchange rates) hoặc các màn hình cấu hình country/tax procedure; với SAP S/4HANA Cloud, những điểm này có thể được thay bằng **configuration activities và ứng dụng được SAP hỗ trợ**. Hãy ghi rõ phương thức cấu hình thực tế cho deployment đã chọn.

### 6.1. Tax procedure, tax code và tax account là ba lớp khác nhau

| Lớp | Chức năng | Ví dụ lỗi khi chưa khảo sát |
|---|---|---|
| **Tax calculation procedure** | Định nghĩa logic/condition cấu thành thuế, các bước tính và cách chuyển kết quả | Cùng một procedure bị áp cho tình huống có cấu trúc luật khác mà không phân tích |
| **Tax determination / tax code** | Chọn loại xử lý/thuế suất phù hợp cho dòng giao dịch, dựa trên điều kiện và dữ liệu | Tax code được chọn chỉ theo vendor country dù place of supply khác |
| **Account determination / tax reporting mapping** | Ghi vào GL nào, hiển thị ở dòng báo cáo nào, có khấu trừ/điều chỉnh không | Số tiền tính đúng nhưng vào sai GL hoặc sai chỉ tiêu kê khai |

Trong SAP, có cơ chế gắn **tax calculation procedure theo country**; tuy nhiên **chính sách áp dụng cho chứng từ** vẫn phải dựa trên mô hình tổ chức, dữ liệu đầu nguồn và các điều kiện nghiệp vụ. Một tax code tên “EX” không đủ chứng minh giao dịch đã được miễn thuế hợp pháp.

## 7. Chính sách ngoại tệ phải được phê duyệt riêng

### 7.1. Phân biệt các đồng tiền

| Đồng tiền | Vai trò | Quyết định cần có |
|---|---|---|
| **Document/transaction currency** | Đồng tiền ghi trên hóa đơn, hợp đồng hoặc dòng giao dịch, ví dụ USD | Currency của hợp đồng và chứng từ; có ngoại lệ không? |
| **Company code/local currency** | Đồng tiền cơ sở dùng ghi sổ pháp nhân, ví dụ VND | Company code currency, nguyên tắc ghi nhận và làm tròn |
| **Group/ledger currencies** | Đồng tiền bổ sung để phục vụ tập đoàn/sổ song song khi có cấu hình | Currency type, ledger applicability, tỷ giá và phương pháp dịch chuyển |
| **Tax reporting currency** | Đồng tiền cơ quan quản lý yêu cầu trên báo cáo/khai thuế | Nguồn tỷ giá pháp định, thời điểm quy đổi, chứng từ chứng minh |
| **Payment currency** | Đồng tiền thực tế thanh toán hoặc ngân hàng xử lý | Chuyển đổi khi clearing, phí và chênh lệch tỷ giá |

Đặc biệt với **SAP S/4HANA**, cấu trúc **currency types, ledger/Universal Journal** cần được thiết kế từ giai đoạn đầu. Một số lựa chọn tiền tệ và cấu trúc sổ kế toán **khó hoặc không thể đổi trực tiếp sau khi đã có giao dịch**; không dùng một bút toán điều chỉnh để “sửa” thiết kế tiền tệ sai.

### 7.2. Chính sách tỷ giá không chỉ là một con số

Cần xác nhận:

- **Nguồn tỷ giá:** nguồn được phép, bộ phận duy trì, quy trình kiểm tra/chốt, phương án khi nguồn không có dữ liệu.
- **Exchange rate type:** loại tỷ giá dùng cho ghi nhận, đánh giá, reporting hoặc nhu cầu khác; không tự suy rằng **M** luôn đáp ứng mọi mục đích.
- **Quotation direction / currency pair:** số đơn vị tiền tệ báo giá theo chiều nào, có direct/indirect quotation hoặc translation ratio không.
- **Ngày áp dụng:** posting date, document date, tax date, ngày nghĩa vụ hoặc ngày ngân hàng theo đúng loại giao dịch và chính sách.
- **Rounding/decimal:** quy tắc số thập phân và xử lý chênh nhỏ giữa tài liệu thuế, FI, thanh toán và reporting.
- **Revaluation:** tiền tệ khoản mục mở, các tài khoản tiền tệ cần đánh giá cuối kỳ, phương pháp xử lý chênh lệch và hoàn nhập theo chuẩn kế toán phù hợp.
- **Thay đổi tỷ giá sau ghi sổ:** khi nào là điều chỉnh chứng từ nguồn, khi nào là chênh lệch tỷ giá lúc clearing hoặc đánh giá; quy trình phê duyệt.

**Không được lấy tỷ giá của công ty mẹ để áp cho khai thuế địa phương** nếu quy định của jurisdiction đòi nguồn tỷ giá hoặc thời điểm khác. Ngược lại, không sử dụng tỷ giá phục vụ báo cáo thuế làm chuẩn cho toàn bộ ledger nếu chính sách kế toán quy định khác.

### 7.3. Ví dụ độc lập: ngoại tệ không quyết định quốc gia chịu thuế

Giả sử company code **VN01** dùng VND, nhận invoice phải trả **1.000 USD** (trong ví dụ này **bỏ qua thuế, phí ngân hàng, chênh lệch do advance và mọi chứng từ liên quan khác**). Tỷ giá hạch toán lúc ghi hóa đơn được phê duyệt là **25.000 VND/USD**, khi thanh toán là **25.300 VND/USD**.

~~~text
Giá trị ghi nhận công nợ ban đầu  = 1.000 x 25.000 = 25.000.000 VND
Giá trị VND chi ra khi thanh toán = 1.000 x 25.300 = 25.300.000 VND
Chênh lệch tỷ giá thực hiện       = 25.300.000 - 25.000.000
                                 = 300.000 VND (lỗ tỷ giá trong giả định)
~~~

Với các giả định trên, **300.000 VND** liên quan đến việc **thanh toán một khoản phải trả ngoại tệ**; đây không phải “thuế đầu vào”, không phải mức thuế suất và không làm thay đổi nước chịu thuế của hàng hóa/dịch vụ. Khi có **đánh giá công nợ ngoại tệ cuối kỳ trước khi thanh toán**, phải xem cả chứng từ valuation/hoàn nhập và cách clearing thực tế; không ghi trùng chênh lệch.

## 8. Ví dụ dự án: xác định phạm vi trước cấu hình cho công ty có giao dịch quốc tế

### 8.1. Dữ kiện giả định

Tập đoàn có **company code VN01**, pháp nhân được thành lập tại Việt Nam, ghi sổ công ty bằng **VND**. Tập đoàn muốn có báo cáo nhóm bằng **USD**, nhưng thiết kế currency type/ledger chưa được phê duyệt. Công ty có một plant sản xuất ở Việt Nam, phát sinh các giao dịch:

1. Bán thành phẩm cho khách hàng nội địa, xuất hóa đơn bằng VND.
2. Mua linh kiện từ một nhà cung cấp ở nước A, hóa đơn bằng USD, hàng đưa tới plant ở Việt Nam.
3. Mua dịch vụ phần mềm từ nhà cung cấp ở nước B, hóa đơn bằng USD.
4. Bán thành phẩm cho khách hàng ở nước C, hàng rời kho ở Việt Nam; hợp đồng bằng USD.
5. Giao hàng giữa VN01 và một công ty liên kết tại nước D.

Đây là **dữ kiện đào tạo**, không xác nhận nghĩa vụ thuế của Việt Nam hoặc nước A–D. Chỉ Finance/Tax và đơn vị tư vấn pháp lý chịu trách nhiệm mới có thẩm quyền quyết định cách áp chính sách cụ thể.

### 8.2. Ma trận khảo sát mẫu

| ID | Luồng, quốc gia liên quan | Cần xác nhận về thuế | Cần xác nhận về ngoại tệ/localization | Trạng thái trước cấu hình |
|---|---|---|---|---|
| VN01-S01 | Bán nội địa tại Việt Nam | Loại hàng, tax classification, kỳ/điểm phát sinh nghĩa vụ, hóa đơn và báo cáo | VND; loại chứng từ/eInvoice và numbering hợp lệ cho release | **Pending Tax approval** |
| VN01-P01 | Mua hàng từ A, nhập về Việt Nam | Trách nhiệm nhập khẩu, hồ sơ thuế/phí hải quan, điều kiện khấu trừ nếu có | Invoice USD, quy tắc quy đổi, account assignment hàng nhập | **Pending Customs/Tax** |
| VN01-P02 | Dịch vụ từ B | Nơi cung cấp/tiêu thụ, nghĩa vụ thuế/WHT nếu có, thời điểm và hồ sơ chứng minh | Invoice USD, payment, WHT/reporting compatibility | **Pending Tax/WHT** |
| VN01-S02 | Bán sang C, xuất từ Việt Nam | Điều kiện và bằng chứng cho chế độ thuế tương ứng; quốc gia đăng ký khác nếu có | Hóa đơn USD, reporting currency, chứng từ xuất khẩu/eDocument | **Pending Export/Tax** |
| VN01-IC01 | Intercompany với công ty tại D | Phân loại sale/transfer, quyền sở hữu, chứng từ và thuế tại từng jurisdiction | Intercompany reconciliation, group currency, transfer price policy | **Pending Legal/Finance** |

Khi chưa có phê duyệt, **chưa tạo các tax code cuối cùng** chỉ bằng cách suy từ mã giao dịch trong bảng. Người triển khai có thể chuẩn bị **prototype cấu hình trong môi trường phù hợp** với giả định được đánh dấu rõ, nhưng không được sử dụng prototype như chính sách đã duyệt trong vận hành hoặc migration.

### 8.3. Mẫu quyết định được phê duyệt

Giả sử nhóm Tax đã xác nhận **chỉ riêng một luồng bán hàng thử nghiệm nội địa** với mức thuế **giả định để kiểm thử 8%** (số giả định **không đại diện thuế suất pháp luật hiện hành**), base 100.000.000 VND, không có giảm giá hoặc phí ngoài base:

~~~text
Tax base trong test case = 100.000.000 VND
Mức thuế thử nghiệm      = 8% (giả định)
Tax amount kỳ vọng       = 100.000.000 x 8% = 8.000.000 VND
Gross invoice           = 108.000.000 VND
~~~

Từ một expected result như vậy, test phải kiểm tra **đúng tax base**, **8.000.000 VND vào dòng/tài khoản thuế phù hợp trong môi trường thử nghiệm**, **số tiền phải thu 108.000.000 VND** và **phân loại trên báo cáo thử nghiệm**. Chỉ phép nhân đúng **chưa chứng minh policy đúng**: phải lưu cả **điều kiện, tình huống đầu nguồn, hiệu lực, chứng từ mẫu và phê duyệt**.

### 8.4. Ma trận kết quả mong đợi cho hai chiều

| Test | Đầu vào | Kiểm chứng kết quả |
|---|---|---|
| **Tax determination** | Domestic billing, material classification, ship-to, dates, company code, giả định policy đã duyệt | Tax treatment, base, amount, GL, reporting category, eDocument status nếu áp dụng |
| **Foreign-currency AP** | Invoice 1.000 USD, local VND, rate 25.000 và thanh toán rate 25.300 | Local currency amounts, open item, clearing, FX difference 300.000 VND (trong giả định) |
| **Cross-border sale** | Ship-from VN, ship-to C, invoice USD, chứng từ vận chuyển | Quốc gia/jurisdiction cần xác minh, bằng chứng cho treatment, currency translation, eDocument và reporting |
| **Policy change** | Chứng từ trước/sau ngày hiệu lực, credit memo tham chiếu chứng từ trước | Tax determination theo rule có hiệu lực phù hợp, điều chỉnh không làm mất lịch sử |

## 9. Kết quả bắt buộc của giai đoạn tiền cấu hình

Khi kết thúc discovery, nhóm triển khai nên có **bộ hồ sơ**:

| Deliverable | Nội dung tối thiểu | Người chịu trách nhiệm xác nhận |
|---|---|---|
| **Country & legal entity inventory** | Danh mục pháp nhân, company code, địa điểm, tax registrations, phạm vi SAP | Legal, Finance, Global Process Owner |
| **Business scenario map** | Dòng P2P/O2C/FI, luồng quốc tế, chứng từ và dữ liệu quan trọng | Business Process Owners, SD/MM/FI |
| **Tax policy matrix** | Country/jurisdiction, rule, exception, tax point, effective dates, nguồn, trạng thái phê duyệt | Local Tax/Legal |
| **Currency & FX policy** | Currency types, tỷ giá, nguồn, thời điểm, valuation, rounding và chủ sở hữu | Finance, Treasury, Group Accounting |
| **Localization fit–gap** | Standard support theo release, kích hoạt, add-on/external engine, gap và phương án | SAP Solution Architect, Functional Leads |
| **Mapping blueprint** | Tax codes/procedures/GL/reporting, BP/material fields, org units, integration points | FI/SD/MM Functional, Master Data |
| **UAT evidence matrix** | Test data, expected tax/FX postings, reporting output, negative/boundary cases | Tax/Finance Key Users, QA |
| **Open issues & decision log** | Quyết định chưa duyệt, phụ thuộc pháp lý, chủ sở hữu và thời hạn xử lý | Project Lead cùng owner liên quan |

### 9.1. Quy trình phê duyệt có điểm chặn

~~~mermaid
flowchart TD
    A["Khảo sát pháp nhân, quốc gia, transactions"] --> B["Lập tax/currency policy matrix"]
    B --> C{"Có căn cứ, hiệu lực, owner phê duyệt?"}
    C -->|Chưa| D["Ghi open issue, yêu cầu Tax/Finance xác nhận"]
    D --> B
    C -->|Có| E["Kiểm tra SAP localization/release và fit-gap"]
    E --> F{"Giải pháp được chấp thuận?"}
    F -->|Chưa| G["Design decision + đánh giá tích hợp/extension"]
    G --> E
    F -->|Có| H["Chốt blueprint và expected test cases"]
    H --> I["Cấu hình, tích hợp, kiểm thử và đối chiếu"]
~~~

Chỉ nên mở quyền đưa vào cấu hình chính thức khi **nguyên tắc nghiệp vụ**, **scope**, **ngày hiệu lực**, **data ownership**, **giải pháp phần mềm** và **tiêu chí kiểm thử** đã rõ. Thay đổi luật sau khi go-live phải là một **controlled change** có đánh giá tác động đến chứng từ mới, chứng từ quá khứ, báo cáo và regression tests.

## 10. Những cấu hình SAP thường được khảo sát sau khi chốt chính sách

| Khu vực | Khía cạnh thiết kế | Điểm kiểm chứng |
|---|---|---|
| **Enterprise structure** | Country trên company code, plant, sales/purchasing organization, local registrations | Khóa tổ chức phù hợp policy và reporting unit |
| **FI tax** | Tax calculation procedure, tax codes/conditions, tax accounts và reporting mapping | Tax base/tax amount, accounting entries, effective dates và exceptions |
| **SD taxes** | Customer/material classifications, tax determination conditions, ship-from/to, billing data | Chứng từ billing mang đúng treatment và loại báo cáo |
| **MM/AP taxes** | PO/invoice tax code, import charges, supplier tax data, WHT nếu có | Supplier invoice, input tax/WHT, accounts và reporting |
| **FI/CO integration** | GL mapping, tax accounts, cost/profit center và reporting dimensions | Không trộn tax liability với inventory valuation, revenue hoặc FX gain/loss |
| **Currency/ledgers** | Company code currency, group/other currencies, exchange rate types, valuation methods | Amounts trong document/local/group currency và chênh tỷ giá |
| **Statutory reporting** | DRC/eDocuments, invoice format/numbering, tax returns, interfaces | Số liệu báo cáo truy về chứng từ và trạng thái gửi/nhận |
| **Security & control** | Người duy trì tax/rate/master data, người phê duyệt và lịch sử thay đổi | Segregation of duties và change log |

**Chú ý tới thời điểm thay đổi:** tax code, condition record hoặc exchange rate có thể được chọn dựa trên ngày nghiệp vụ khác nhau. Một mã thuế hoặc tỷ giá còn “active” tại thời điểm kiểm tra chưa có nghĩa nó đã áp dụng đúng cho hóa đơn của kỳ trước.

## 11. Đối chiếu liên phân hệ: chứng minh chính sách đã được thực hiện đúng

Việc kiểm tra chỉ ở màn hình cấu hình không đủ. Cần theo dõi **một giao dịch mẫu từ đầu đến cuối**:

### 11.1. Bán hàng (O2C)

1. Đọc **customer master/BP**, material classification, company code, sales area và địa chỉ giao hàng.
2. Đọc **sales order**, shipping, billing, điều kiện tính thuế và ngày liên quan.
3. Đối chiếu **billing document → accounting document**: doanh thu, thuế đầu ra (nếu áp dụng), phải thu, document/local/parallel currency.
4. Đối chiếu **tax line items → statutory report/eDocument** và trạng thái gửi/nhận, khi scope có chức năng đó.
5. Thử **return/credit memo** để chắc rằng tài liệu điều chỉnh tham chiếu đúng chứng từ và chính sách tương ứng.

### 11.2. Mua hàng (P2P)

1. Đọc **vendor/BP**, tax IDs, WHT data, PO/service data, địa điểm giao và điều kiện hợp đồng.
2. Đối chiếu **goods receipt/service entry** với **supplier invoice** và chứng từ hải quan/chi phí nhập khẩu nếu có.
3. Kiểm tra **thuế đầu vào, WHT, công nợ, GR/IR và bút toán FI** theo chính sách đã phê duyệt.
4. Kiểm tra **payment/clearing** đối với ngoại tệ và phân biệt FX differences với tax adjustments.
5. Đối chiếu **báo cáo thuế/WHT** với tax items và chứng từ gốc.

### 11.3. Ngoại tệ và closing

Đối chiếu **document currency → local currency → group/ledger currency** ở posting, sau đó kiểm tra **foreign currency valuation** đối với khoản mục tiền tệ cuối kỳ theo chính sách. Trong SAP ERP hoặc S/4HANA có thể gặp các giao dịch như **OB08** để duy trì tỷ giá và các công cụ **foreign currency valuation** (ví dụ FAGL_FCV trong mô hình phù hợp); với phiên bản cloud dùng ứng dụng và quy trình được hỗ trợ. Chọn hệ thống/version trước khi xác định transaction.

Chỉ kết luận sai lệch khi hai bên đang so **cùng company code, ledger, fiscal period, document status, currency type và exchange rate date**. Ví dụ số liệu USD trên hóa đơn và số VND trên sổ cái không thể được xem là “lệch” nếu chưa quy đổi đúng.

## 12. Những lỗi thiết kế xuất hiện khi cấu hình quá sớm

| Triệu chứng | Giả định sai phổ biến | Hướng xử lý trước khi sửa cấu hình |
|---|---|---|
| Chọn sai thuế cho hóa đơn xuyên biên giới | Chỉ dựa vào quốc gia vendor/customer | Xác định place of supply, ship-from/to, legal entity, registration và loại giao dịch |
| Thuế tính đúng số nhưng lên sai báo cáo | Chỉ tập trung tax rate, bỏ tax category và reporting mapping | Đối chiếu tax items, GL, return boxes/fields, eDocument requirements |
| Hàng xuất khẩu mặc định 0% | Cho rằng mọi giao dịch ship ra nước ngoài đều tự đủ điều kiện | Kiểm tra chính sách, chứng từ chứng minh và ngoại lệ theo jurisdiction |
| Nhiều công ty dùng chung policy dù nghĩa vụ khác | Lẫn country of incorporation với tax registration country | Lập ma trận legal entity–registration–business flow |
| Cấu hình WHT cho mọi invoice vendor nước ngoài | Đồng nhất foreign vendor với đối tượng phải khấu trừ | Xác minh loại dịch vụ/khoản thanh toán, treaty/exemption, tax point |
| Sai tiền tệ tax reporting | Giả định document currency luôn là reporting currency | Xác nhận yêu cầu báo cáo và nguồn/thời điểm tỷ giá hợp lệ |
| Chênh lệch tỷ giá bị ghi vào tài khoản thuế | Trộn tax amount với clearing hoặc valuation differences | Truy line items FI theo loại nghiệp vụ, currency/rate và account determination |
| Cần thay company code currency sau go-live | Không chốt currency/ledger blueprint trước giao dịch | Đánh giá thiết kế lại và ảnh hưởng migration/ledger với Finance/Architect |
| Tax code mới làm thay đổi cách xử lý chứng từ lịch sử | Không quản lý ngày hiệu lực/điều chỉnh theo chứng từ gốc | Thiết kế effective dating, revision và regression test |
| Thiếu hóa đơn điện tử dù FI post đúng | Không đánh giá scope localization/eDocument khi thiết kế | Kiểm tra chứng từ nguồn, output format, interface, status và lỗi gửi |
| Tỷ giá hạch toán khác bảng tỷ giá được duyệt | Sai type/date/direction hoặc nguồn dữ liệu | Đối chiếu OB08/app rates, chứng từ, approval và posting date |
| Không thể tự động hóa trong cloud | Thiết kế dựa trên SAP GUI/ABAP custom chưa được hỗ trợ | Xác nhận release, extensibility và chuẩn cấu hình trước build |

Với mỗi lỗi, trước tiên phải xác định nó nằm ở **business policy**, **master data**, **transaction attributes**, **SAP configuration**, **integration** hay **reporting**. Chỉnh một tax code để che thiếu thông tin pháp nhân hoặc địa điểm giao dịch thường tạo thêm sai lệch ở các luồng khác.

## 13. Bài thực hành: xác định scope và phát hiện điều còn thiếu

### Đề bài

Một doanh nghiệp chuẩn bị triển khai SAP S/4HANA cho hai company code:

- **VN10:** pháp nhân ở Việt Nam; local currency **VND**, dự kiến báo cáo tập đoàn bằng **USD**.
- **DE20:** pháp nhân ở Đức; local currency **EUR**, dự kiến báo cáo tập đoàn bằng **USD**.
- **Sản phẩm:** vật tư A là linh kiện mua; FG-B là thành phẩm sản xuất.
- **Luồng 1:** VN10 mua A từ nhà cung cấp ở Đức, invoice **USD**, nhận tại plant ở Việt Nam.
- **Luồng 2:** VN10 bán FG-B cho khách ở Việt Nam, hóa đơn **VND**.
- **Luồng 3:** DE20 bán FG-B cho khách ở một quốc gia khác tại châu Âu, hóa đơn **EUR**.
- **Luồng 4:** VN10 mua dịch vụ tư vấn từ nhà cung cấp nước ngoài, invoice **USD**.
- **Luồng 5:** VN10 có khoản phải trả **2.000 USD** đã ghi theo tỷ giá **25.000 VND/USD**, thanh toán theo tỷ giá **25.200 VND/USD**; giả định không có thuế, phí, hedging, valuation trung gian và các biến động khác.

Nhóm dự án **chưa** nhận được xác nhận về các tax registrations ngoài nước thành lập, legal/tax treatment cho bốn luồng đầu, country localization coverage theo release, tỷ giá pháp định cho báo cáo thuế và chính sách WHT. Chính sách ghi sổ và nguồn tỷ giá cho **luồng 5** đã được Finance duyệt chỉ cho phép tính thử.

**Yêu cầu:**

1. Xác định ít nhất **sáu thông tin** phải được phê duyệt trước khi cấu hình thuế/currency cho VN10 và DE20.
2. Với từng luồng 1–4, lập **một hàng** gồm pháp nhân, quốc gia/vị trí cần đánh giá, tax treatment **chưa xác nhận**, hồ sơ/chứng từ nguồn và người duyệt.
3. Giải thích vì sao không thể chọn tax code cho luồng 1 chỉ từ invoice USD và vendor ở Đức; hoặc cho luồng 3 chỉ từ việc khách ở châu Âu.
4. Tính giá trị công nợ ban đầu, tiền thanh toán quy VND và chênh lệch tỷ giá của **luồng 5** trong các giả định.
5. Liệt kê năm bằng chứng/test results cần lưu để chứng minh cấu hình SAP đúng sau khi chính sách được duyệt.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

**1. Thông tin trước cấu hình:** (i) legal entity, company code, plant và tax registration; (ii) place of supply/ship-from/ship-to cho từng luồng; (iii) loại hàng/dịch vụ và policy/tax point; (iv) policy owner và văn bản/ngày hiệu lực; (v) currency type, local/group/reporting currencies, tỷ giá và nguồn; (vi) release/deployment và localization fit–gap; (vii) WHT/import duties/eInvoice khi liên quan; (viii) account/reporting mapping.

**2. Ma trận minh họa:**

| Luồng | Pháp nhân và địa điểm cần đánh giá | Chính sách cần xác nhận | Chứng từ và owner |
|---|---|---|---|
| 1 | VN10, nhà cung cấp Đức, hàng nhập đến Việt Nam | Thuế/phí nhập khẩu, điều kiện thuế đầu vào, ownership và accounting | PO, GR, customs/import docs, supplier invoice; Local Tax/Customs/Finance |
| 2 | VN10, bán/giao tại Việt Nam | Phân loại FG-B, tax point, thuế/hóa đơn và báo cáo | Sales order, delivery, billing, eDocument; Local Tax/SD |
| 3 | DE20, nơi giao hàng và nước khách ở châu Âu | Place of supply, điều kiện giao, registrations/bằng chứng và chính sách thuế tương ứng | Delivery, billing, tax registrations; Local Tax/Legal tại các nước liên quan |
| 4 | VN10, nơi cung cấp/tiêu dùng dịch vụ, quốc gia nhà cung cấp | Loại dịch vụ, nghĩa vụ thuế/WHT nếu có, điều kiện hợp đồng, tax point | Contract/service PO, supplier invoice/payment; Local Tax/Finance |

**3.** Ngoại tệ hoặc địa chỉ đối tác chỉ là một phần dữ liệu; thuế phụ thuộc **pháp nhân, nơi cung cấp/tiêu thụ, hàng/dịch vụ, registrations, chính sách có hiệu lực và chứng từ chứng minh**. “Châu Âu” không đủ xác định một jurisdiction hoặc treatment duy nhất.

**4.** Công nợ ban đầu = 2.000 × 25.000 = **50.000.000 VND**. Thanh toán = 2.000 × 25.200 = **50.400.000 VND**. Chênh lệch = **400.000 VND lỗ tỷ giá** cho khoản phải trả theo giả định; không phải tiền thuế.

**5.** Ví dụ: approved policy/decision ID và effective date; BP/material tax data và địa điểm giao; chứng từ SD/MM/FI mẫu; accounting document với tax/FX line items, amounts và currency types; expected-vs-actual tax report/eDocument; bảng tỷ giá/nguồn/date; hồ sơ kết quả UAT cho cả ca bình thường và ngoại lệ.

</details>

## 14. Checklist trước khi đưa thiết kế vào cấu hình

- [ ] Đã chốt **legal entities, company codes, plant/location, quốc gia, tax registrations và reporting units**.
- [ ] Có ma trận **P2P/O2C/FI/intercompany** theo từng quốc gia và từng loại giao dịch trọng yếu.
- [ ] Mỗi tax treatment ghi rõ **jurisdiction, tax base, rule/exception, tax point và effective dates**.
- [ ] Local Tax/Legal đã **phê duyệt căn cứ**; mục chưa rõ nằm trong open-issue register và chưa bị gán mặc định.
- [ ] Đã phân biệt **mã thuế suất 0%, miễn/không chịu thuế và ngoại lệ** khi chính sách yêu cầu.
- [ ] Đã xác nhận **SAP release, deployment, localization support, eDocument/DRC, WHT và giải pháp tích hợp** nếu cần.
- [ ] Đã chốt **company code/group/ledger/reporting currencies, source/rate type/date, rounding, FX valuation và clearing**.
- [ ] Có **BP/material/org master data owners** và quy tắc lưu thông tin theo hiệu lực.
- [ ] Có mapping dự kiến **tax procedure/code/conditions, GL, reporting và FI–SD–MM**; không làm mất chuỗi truy vết chứng từ.
- [ ] Đã xây **positive/negative/boundary test cases**, bao gồm cross-border, policy changes, return/credit memo và thanh toán ngoại tệ.
- [ ] Có **decision log, approval và change control** để xử lý thay đổi chính sách sau go-live.

**Kết luận nghiệp vụ:** Trước khi cấu hình thuế và ngoại tệ, phải biết **pháp nhân nào, hoạt động ở đâu, giao dịch gì, nghĩa vụ phát sinh theo chính sách nào và từ ngày nào**, đồng thời xác nhận **phiên bản SAP có đáp ứng các đặc thù quốc gia và tiền tệ**. Chỉ khi đã chốt phạm vi và lưu bằng chứng, nhóm SAP Functional mới có căn cứ cấu hình tax determination, tài khoản, tỷ giá, báo cáo và kiểm tra kết quả xuyên suốt **SD/MM → FI/CO → chứng từ pháp định** một cách nhất quán.
